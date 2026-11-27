# SCI parity implementation and qualification — 2026-11-20

The new distribution now contains the reviewed SCI functionality, assembled over two
pinned Hermes releases. Development remains in `boltzmannlabs/sci_test`, under this
`distribution/` checkout. No Git commit or push was made in this implementation pass.

The comparison source is `/home/boltzmann20/storage2/Perception_agent`, revision
`159146332ddecaee1cf459dc060ea5eebfceef52`, plus explicitly reviewed newer source changes.
Only code and distributable resources were ported. Existing profiles, conversations,
credentials, memories and private configuration were not copied. Existing installed SCI
launchers and live state were preserved.

## Implemented capabilities

| Area | Result and ownership |
| --- | --- |
| Boltzmann connection | Masked login/quick setup, aliases, verification/account panel, profile-owned key and authorization; rejected replacements preserve the working key. |
| Models | Public gateway default and exact retired-address migration; authorized discovery, first-connection DiscoveryRSI/medium when supported, preserved later choices, synchronous/asynchronous requests and wire-only normalization. |
| Usage | Gateway-returned token/account/credit fields. SCI performs no local pricing or credit-deduction POST. Reasoning visibility stays separate from effort. |
| Context | Native compression with 32K admission, route-owned output reservations, helper-size fitting, protected-input refusal and preflight when switching to a smaller budget. Missing deployment metadata remains an estimate. |
| Scientific execution | All 130 installed catalog keys reconciled, schemas/contracts, exact CSV/structure validation, scientific tool-first policy, module restrictions and actual-artifact reporting. |
| Receipts/jobs | Separate profile receipt storage, safe migration, pre-upload capacity, job links, active/unknown protection, terminal retention and durable assignment effect limits. |
| Scientific approvals | Session YOLO recommendations use the native clarification tool. Eligible delivered input/data questions wait 120 seconds; provider/user-required approvals remain explicit without a timeout. Cancel/skip/failure grants nothing. |
| Profiles | Native create/update/list, separate Select-all sections, credential choices, optional source-access review and automatic supported local/Docker readiness. |
| Activation/model library | Main/fresh deactivation, named-profile resume, visible owner label, shared LLM availability with independent selected models, reviewed current Codex file references and native model-management `/login`. |
| Integrations/skills | ToolUniverse/PubMed definitions, managed dependencies, explicit tool grants and handshake recovery; capability overview and scientific catalog. Existing exclusions and custom configurations are preserved. |
| Specialists | Named definitions, Markdown instructions, on-demand sources/code, exact report delivery, ownership-bound stop/steer/status, frozen assignments and selected tools/modules. |
| Specialist hierarchies | Reviewed child grants, dependent artifacts, durable submission limits, schema-v2 hierarchy packages, child-first publication/recovery and destination review. No copied credentials/references/run history. |
| Conversations | Independent main/side views, hidden completions buffered for their owner, human-only complete retained resume/export, editable queue picker and Ctrl+C running-task choices over native gateway detachment. |
| Browser | Current SCI presentation, model effort controls, ranked title search, editable FIFO, voice input/read-aloud, side snapshots, explicit chat handoff, activity/output cards and scoped file previews/download tickets. |
| Omics | Optional reviewed creation of a new native instruction starter. Existing personas/selections are preserved; instructions do not grant execution access. |
| AgriFormulations | Four skills and a checksum-verified managed package, explicit profile workspace, numerical/recovery/editor/report coverage and A/B/A launcher isolation. |
| Desktop | Both official pinned desktop workspaces retain native dependency policies and receive SCI branding, onboarding and scientific navigation. |
| Installation/updates | Independent source installer, atomic per-step failure/retry evidence, managed environment generations, local Windows launcher, clean pinned assembly verification and reviewed pin/rebuild upgrades. |

See [IMPLEMENTATION_PROGRESS.md](IMPLEMENTATION_PROGRESS.md) for all 20 steps and the
[patch register](../distribution/patches/README.md) for each native seam and removal condition.
Candidate uses 33 patches; baseline uses 36, including its compatibility backports.
Science behavior stays in owned packages/adapters. Hermes remains the agent, gateway,
session database, delegation engine, scheduler, execution backends and desktop framework.

## Verification

All Python suites use `distribution/scripts/test.py` → native `scripts/run_tests.sh`,
new temporary homes and controlled transports. Counts below are separate lanes; do not
add overlapping test selections as a count of unique tests.

| Check | Baseline v0.23.0 | Candidate v0.23.1 |
| --- | --- | --- |
| Full packaged SCI suite | 500 passed | 500 passed |
| Selected native interfaces | 724 passed, 1 Windows-only skip | 724 passed, 1 Windows-only skip |
| Native compression/context | 354 passed | 354 passed |
| Additional queue/history/contracts | 75 passed | 78 passed |
| Desktop typecheck/test/build | Passed; 20 tests | Passed; 20 tests |
| Actual desktop chat/reload | Passed; 3 local requests | Passed; 3 local requests |
| Long CLI profile/side/resume journey | Passed; 57 local requests | Passed; 57 local requests |
| Actual formulation launcher A/B/A | Passed | Passed |
| Fresh assembly reproduction | 23,262 identical files | 24,293 identical files |

The SCI web application passes **424 tests**, typecheck and production build. Its current
real-browser journey passes nine pages, four loopback model requests, independent side
chat/Ctrl+/, reviewed profile creation and rejected-login error display. Native file
permissions/session ownership and path-bound download tickets remain enforced.

Each long CLI journey checks three profile round trips, four independent main/side
contexts, 3,420 retained transcript lines, complete human resume, stable request/tool
prefixes, role alternation and credential separation. Real cached-image Docker A/B/A
and MCP initialize/tools-list handshakes also pass. No production scientific submission,
model inference or account deduction was used for qualification.

The source/test fingerprint in `../evidence/parity-final/maintained-source.json` matches
the full-suite source in the isolated NVMe qualification copy byte for byte. Reports
include exact commands, run IDs, pins and fingerprints. Earlier failed/historical results
are kept separately and are not described as passing.

## Portability corrections found during verification

- Windows assembly verification now normalizes saved backslashes before comparing
  patch paths. CLI subprocesses/logs use UTF-8 explicitly, and the CMD launcher prefers
  its installed bootstrap interpreter over the Windows Store alias or stale host PATH.
- Windows specialist grants use native canonical profile keys during creation and
  restoration. Cross-profile denial remains in place.
- The original AgriFormulations wheel is retained byte for byte. A tracked package-only
  patch replaces process-signalling probes with portable `psutil.pid_exists` in request
  admission and status. Assembly derives `1.3.0+sci1`, regenerates wheel records, verifies
  hashes and builds a new PM environment. Scientific algorithms/data are unchanged.
- Native queue persistence tests now provide writable transports for emitted events;
  ordering/restart/alternation assertions are unchanged. Unix permission-bit assertions
  are host-marked rather than incorrectly applied to Windows.

## Platform and release boundaries

Fresh CLI installation completed in a new Linux workspace. Windows 11 reference,
runtime/scientific dependency installation, source verification and CMD launch passed
in a separate Desktop test workspace. The real ConPTY journey passes seven loopback requests covering main/side, Ctrl+/,
A → B → A, complete resume/continued chat, and background detach/result restoration. The fixed four-file Windows lane passes
14 tests, with two correctly skipped POSIX cases. The broader Windows lane passes 74 tests across 16 files, with three correctly
skipped POSIX tests. The final seven-request Windows ConPTY journey also passes the Ctrl+C menu,
background completion and retained-result resume without resubmission.

This is an implementation/qualification result, **not a production installer release**:

- One loaded Windows cold-start attempt reached the native readiness deadline without
  sending a user request; a subsequent fresh journey completed. Cold-start performance
  under arbitrary contention is not guaranteed.
- No macOS host was available. Signed Windows/macOS installers and a published release
  feed are not supplied by these code changes.
- Actual Linux Electron tests used a private Xvfb test display. This host still needs
  approved Chromium sandbox provisioning for normal desktop launch; security settings
  were not changed.
- Private gateway deployment limits, real service credentials and production scientific
  workflows still need approved service qualification. Controlled tests cannot establish
  deployed model metadata or backend scientific correctness.
- No existing live profiles/chats were migrated. Any future migration remains explicit,
  copy-only and reviewed.

## Try the implementation

```bash
cd /home/boltzmann20/storage2/sci-hermes-prototype/distribution
./bin/sci-prototype --cli
# Or start another completely new test home:
./bin/sci-prototype --state-set parity-review --cli
# Browser:
./bin/sci-prototype dashboard --no-open
```

A new home requires its own chosen login. Use `/boltzmann_login` for Boltzmann,
`/login` for native model setup, and `/new` after capability changes. No existing account
was imported for testing. Installation steps are in [INSTALLATION.md](INSTALLATION.md);
feature commands are in [QUICK_START.md](QUICK_START.md).

## Changed files

[PARITY_CHANGE_MANIFEST.json](PARITY_CHANGE_MANIFEST.json) lists every changed/new/deleted
source/resource file and its checksum against initial commit `20da60cf`. Most source changes
are in owned adapters, specialist packages, SCI presentation and compatibility tests.
Regenerated native TS/OpenRPC declarations account for much of the textual diff; the
original formulation wheel accounts for the largest binary addition. Build environments,
qualification homes, raw evidence and user state remain outside source control.

## Resume/login UI follow-up

A user-run `parity-review` CLI exposed missing bare-command picker behavior and nested
account formatting. The running checkout was correct; the earlier direct-ID resume
checks had not covered the promised picker. This is corrected and verified on both
pins. See [RESUME_UI_FIX.md](RESUME_UI_FIX.md). Full SCI coverage now passes 500 cases
per pin, including real-store pagination/search/profile checks and actual terminal
selection/restoration/login rendering. The later SCI-style picker alignment is recorded in
[SCI_RESUME_PARITY.md](SCI_RESUME_PARITY.md); earlier Windows counts above remain
historical and separate from that follow-up.


## SCI visual presentation follow-up

SCI presentation resources now live at the owned CLI/branding boundary. Original
palette dictionaries, CLI base styles and 36 visual resources match the reference
SCI source. The welcome/animation renderers are equivalent after namespace
adaptation. See [UI_PRESENTATION_PARITY.md](UI_PRESENTATION_PARITY.md) for the
current results and scope; earlier verification counts above remain historical.


## Boltzmann execution and progress follow-up

The plugin/contract audit, original SCI rolling progress renderer, native dispatch
checks and complete-response model wait policy are documented in
[BOLTZMANN_EXECUTION_PARITY.md](BOLTZMANN_EXECUTION_PARITY.md). This pass qualifies
531 owned tests and 48 native watchdog/wait-notice tests on each pin. Actual
terminal fixtures verify five rolling updates and completion cleanup. Earlier
controlled-only qualification statements above describe their original runs; this
follow-up also performs the separately requested live scientific verification in
a fresh prototype profile. It does not import historical SCI profiles or chats.
