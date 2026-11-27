# Qualification commands and evidence

Run from the distribution source root. Python checks always use `distribution/scripts/test.py`, which invokes the pinned runtime's canonical `scripts/run_tests.sh`; do not run bare pytest. Each invocation has its own temporary base directory, scrubbed credentials and fake external-login directories.

```bash
python3 distribution/scripts/test.py baseline
python3 distribution/scripts/test.py baseline --upstream
python3 distribution/scripts/test.py candidate
python3 distribution/scripts/test.py candidate --upstream
python3 distribution/scripts/test.py baseline --upstream-context
python3 distribution/scripts/test.py candidate --upstream-context
python3 distribution/scripts/verify.py baseline
python3 distribution/scripts/verify.py candidate
python3 distribution/scripts/fresh_assembly_check.py
```

Full scientific suites cover every packaged Python compatibility test. `--upstream` is a selected regression suite for touched native interfaces; it is not the entire upstream repository test suite. Each test report has a JSON sidecar with command, build pin, run ID and source/test/patch fingerprint. Do not compare counts from runs made while source was changing.

## Application journeys

```bash
python3 distribution/scripts/chat_smoke.py --runtime candidate
python3 distribution/scripts/specialist_cli_smoke.py
python3 distribution/scripts/specialist_cli_smoke.py --package
python3 distribution/scripts/specialist_controls_smoke.py
python3 distribution/scripts/compression_cli_smoke.py
python3 distribution/scripts/shared_model_smoke.py
python3 distribution/scripts/interactive_smoke.py
python3 distribution/scripts/interaction_smoke.py --runtime baseline
python3 distribution/scripts/interaction_smoke.py --runtime candidate
python3 distribution/scripts/codex_reference_smoke.py
python3 distribution/scripts/boltzmann_chat_smoke.py
python3 distribution/scripts/browser_smoke.py
python3 evals/compatibility/boltzmann_wire.py --runtime baseline
python3 evals/compatibility/boltzmann_wire.py --runtime candidate
```

All model responses are controlled local fixtures. The Codex and Boltzmann wire-path checks create separate disposable assemblies with qualification-only transport redirects; normal builds never load those transports. Fake rotating credentials exercise the actual native request path without using an account's credentials. No scientific job or credit-deduction POST is permitted.

The interactive PTY journey checks main/side multi-turn chat, parent completion buffered while side is visible, profile B isolation, A → B → A restoration and saved side context. The browser journey checks eight pages, real chat and native profile creation through the actual wizard, including invalid-name rejection, selected skill copying and a reference-only URL. A fresh browser server can briefly return a session-store-uninitialized 503; qualification checks that it becomes available after gateway initialization.

The profile-wizard journey drives the actual terminal panels rather than supplying mocked wizard answers:

```bash
python3 distribution/scripts/profile_wizard_smoke.py --runtime baseline
python3 distribution/scripts/profile_wizard_smoke.py --runtime candidate
```

It uses separate temporary native profiles and loopback model/authentication services. It checks creation/update cancellation, Select all/Clear selection/individual choices, reference-only sources, actual launcher activation and history restoration, shared LLM access without copied secrets, explicit Boltzmann-key reuse and masked new-key entry. The authentication portion runs in a separate qualification-only assembly with external transports blocked. No production upload, scientific job or credit deduction is permitted. Native configuration is read through `hermes_yaml`; an empty comment-only `.env` is not treated as a copied credential. The harness waits for the actual composer after startup, not just the earlier welcome banner.

The current journey also injects one HTTP 503 and three HTTP 401 responses. It exercises explicit retry, another credential, removal of tools and cancelled replacement; failed attempts must not publish a profile/key, while cancellation must preserve an existing profile's configuration, authorization, persona and credentials byte for byte. It asserts the full scientific policy in the actual model prompt. Each pin completes eleven checks, five controlled model requests and nine local authentication checks. Selection uses the rendered modal's number keys and waits for the native acknowledgement.

`test_scientific_view_readiness.py` separately reproduces the actual `idx_messages_session` initialization race using a native database and event-controlled completion of its index. Activation must use one read-only reader, preserve existing messages and wait for the owner. A permanently unready schema must leave the current profile unchanged and retain its data without performing a repair.

Native default-selection invariants are covered by `test_scientific_profile_defaults.py`: a missing science selection uses the target’s effective global/CLI disabled policy; an explicit empty selection stays empty; enabling a scientific skill clears only its CLI exclusion. Unrelated settings and another platform’s policy survive A→B→A.

For real MCP authentication/setup, run:

```bash
python3 evals/compatibility/mcp_profile_setup.py --runtime baseline
python3 evals/compatibility/mcp_profile_setup.py --runtime candidate
```

This uses actual native initialize/tools-list handshakes against a loopback HTTP fixture and blocks external transports. It asserts rejected-key cancellation/removal, choosing another key, repeated empty selection, exact current-tool grants and cross-profile discovery-token rejection. No `tools/call`, production account or research job is involved. Failure classes are displayed without echoing raw remote exception text or keys. Standalone native probes retain the reviewed definition across reconnect attempts; long-lived connections still refresh saved settings. The canonical native lane includes MCP configuration, redaction, login timeout, rebind and reconnect regressions.

Existing configured plugins and new code reuse are covered by `test_scientific_plugin_preservation.py` and `test_scientific_plugin_reuse.py`. They use native plugin discovery/registry dispatch across profile scopes, verify preserved settings and absent inherited secrets, and cover both CLI selections and browser API creation. Publication failure removes only links created by that attempt. Windows junction execution is not inferred from the Linux result.

Docker preparation fixtures use actual offline client processes: missing image, refusal before approval, failed download, retry, explicit cancellation/timeout and unchanged credentials/state. `test_scientific_dependency_setup.py` similarly preserves a controlled partial managed-install artifact while retry/removal keeps science selections and prevents a broken MCP publication.

```bash
python3 evals/compatibility/docker_profile_execution.py --runtime baseline
python3 evals/compatibility/docker_profile_execution.py --runtime candidate
python3 distribution/scripts/environment_cancel_smoke.py --runtime baseline
python3 distribution/scripts/environment_cancel_smoke.py --runtime candidate
```

The real Docker evaluation requires the configured native sandbox image to be cached; it never pulls it. Its two fresh containers have no network, no parent credential/writable mount, and inspected profile-owned writable paths. It invokes the registered native terminal tool and checks A→B→A, pinned image identity and exact owned-container cleanup. The direct SDK path logs a native logical-CWD warning, not an execution failure; no platform claim is inferred from that log. The cancellation PTY uses a separate offline Docker-client fixture and blocks external HTTP. It approves the operation, observes the owned client alive, presses Ctrl+C, and checks that the CLI remains open with unchanged keys and no published profile. No real image download or scientific job is permitted.

Browser/desktop evidence paths are relative to the independent workspace, so a copied installation cannot overwrite the primary prototype's evidence. `browser_smoke.py --browser-cache /explicit/test-browser/cache` can reuse a reviewed test-browser binary without sharing the application's runtime or state. Its dashboard listens on an ephemeral loopback port. The rejected-login browser assertion intercepts that authentication request locally; no fixture key is sent to a live service.

The installer and bootstrap suites use real temporary Git repositories, verify pin mismatch/retry behavior, and preserve existing files/remotes. Runtime selection checks reject foreign interpreters and stale dependency provenance. The desktop layout tests treat platform layouts as data and exercise filesystem links on the actual host; a Linux run does not exercise Windows junction creation.

The archived specialist-controls journey exercised the former saved-side implementation. It holds real children concurrently in main and side, checks rejected cross-conversation stop, queues steering during an in-flight model request, and stops the side child through its own composer. The persisted outcomes must distinguish completion from interruption. Terminal assertions use a PM-managed `pyte` screen, since raw ANSI writes can update only a portion of an existing line.

The compression journey builds history through twelve ordinary chat turns, switches between controlled 131,072- and 65,536-token gateway windows, and verifies native summarization before continuing on the smaller model. It checks request budgets and identifier continuity. Its server returns 404 on unrelated discovery routes, preventing accidental LM Studio/Ollama detection. The fixture windows respect upstream's 64,000-token minimum; they are not advertised as real deployment limits.

The interaction journey drives masked login cancellation, real main and side clarification, mouse drag-copy, multiline paste, exact PNG transfer through `/side`, concurrent main and side turns, side selection with `/sides`, and targeted Ctrl+C. Its local inference fixture checks that main and sibling histories stay separate. The test also inspects the real session database and checks that temporary sides produce no saved chat rows or messages. OSC52 writes are captured by the private PTY.

The scientific-wire evaluation uses a disposable qualification assembly whose HTTP/socket routes admit only loopback fixtures. It invokes tools through the actual native dispatcher, checks exact uploaded bytes, links the receipt to one returned job ID, observes a confirmed terminal fixture status and verifies a downloaded non-scientific artifact. It checks A→B→A authorization/state separation and retention without a real account. This standalone evaluation is separate from the canonical pytest counts.

The native regression lane includes GUI-data discovery, data-only removal, sealed steward detection and retained desktop data. Maintenance proof uses only `--dry-run`; no actual removal or updater execution is required. The explicit Electron desktop-data override must resolve identically in Python, and a linked destination must be refused before initialization.

## Frontends

```bash
python3 distribution/scripts/ui.py typecheck
python3 distribution/scripts/ui.py test
python3 distribution/scripts/ui.py build
python3 distribution/scripts/desktop.py check
python3 distribution/scripts/desktop.py test
python3 distribution/scripts/desktop.py build
```

`desktop.py prepare` regenerates the complete native desktop workspace from the selected pin. `desktop.py install` provisions its managed frontend dependencies. It is separate from the SCI web workspace to preserve native React/Electron dependency compatibility.

Actual Electron qualification uses a private Xvfb display:

```bash
python3 distribution/scripts/desktop_chat_smoke.py --runtime baseline
python3 distribution/scripts/desktop_chat_smoke.py --runtime candidate
```

This harness currently expects private display `:92`. It uses a dedicated data set and an ephemeral local debugging port. The older native workspace uses its pinned npm lock; the candidate uses pnpm. Managed frontend tooling comes from the candidate PM for both targets. Its test display disables Chromium's sandbox only for that test launch. Normal `desktop.py run` retains sandbox behavior. The test checks native chat, reload/context restoration and visible scientific catalog navigation. Onboarding has separate controlled component checks and an actual fresh-window check.

Native Windows/macOS installers, remote execution backends, long-session GUI endurance and live private-service reachability require additional platform/service qualification. Linux fixture success does not verify these. Production rollout requires the feature-parity gates, rather than a count-only green badge.

The interaction PTY waits for both the profile bar and composer footer before typing. A candidate run typed after the welcome text but before composer initialization, leaving the command as an unsubmitted draft; its zero-request capture is retained in evidence/history/interaction-before-composer-readiness. That harness failure is not counted as a successful application check.

The side-control unit resolves bindings using native get_bindings_for_keys order and active filters. It does not invoke the first registered handler unconditionally: an inactive setup-cancel binding shares Ctrl+Q with the normal side-view close action. Real interaction journeys verify the active behavior.

The additional normal fresh-dashboard handoff is recorded in `handoff-dashboard.json` and `handoff-browser.json`. Unauthenticated HTTP clients receive 401; the browser's native local-session bootstrap authorizes the catalog/account reads without authorizing Boltzmann execution. Eight pages render after owner initialization with zero model requests or entered credentials. The initial session-store 503 responses remain in `history/handoff-native-owner-startup/`; they were verified to recover before any inference request. No browsing path creates a second database writer.

The latest ordinary handoff (`handoff-v5-browser.json`) extends that check to all 21 registered routes at port 19368, including the local manual, separate runtime/distribution versions and managed update status. It uses a fresh independent home and enters no credentials or inference requests. Previous handoff evidence remains intact.

## Extended component journeys

```bash
python3 evals/compatibility/conversation_endurance.py --runtime baseline
python3 evals/compatibility/conversation_endurance.py --runtime candidate
python3 evals/compatibility/dashboard_navigation.py --runtime baseline
python3 evals/compatibility/dashboard_navigation.py --runtime candidate
```

The conversation journey sends 57 loopback model requests, returns 3,420 lines and exercises three A→B→A round trips across four distinct main/side conversations. It compares the actual request's system/developer prefix, complete tool schemas, prior messages, role alternation and explicit profile-specific credential reference every turn. It uses the native `title_generation.model_upgrade_enabled` setting rather than counting auxiliary requests as chat. Incremental ANSI output is checked against the rendered terminal, then `/new now` and `/resume` verify the full retained human transcript and one continued request. A read-only database query verifies exactly one copy of each retained main pair. A transcript is not rerun to display it.

Exploratory harness failures are retained under `history/endurance-*`: implicit OpenAI keys are intentionally not sent to an arbitrary custom host; title-generation requests are distinct; raw ANSI can repaint part of a word; and resuming the already-active session is intentionally a no-op. The final evaluation uses explicit named credential references, visible-screen checks and a real session change. Cancelled obsolete observer runs are not counted as passing. The 111 execution-component source hashes captured in `endurance-component-source.json` remain unchanged by the later dashboard-only fix.

The navigation journey derives all registered routes from SCI's router, starts an independent ordinary home, waits for loading spinners to finish, and visits 21 pages on each backend. File browsing explicitly selects the owned workspace; no existing user home is browsed. Login/inference submissions and external browser requests are blocked. The manual must render bundled scientific instructions at `/manual`, and System must show both versions and no in-place update action. Only initial session-store 503s can recover, and each must become HTTP 200. A missing endpoint or unresolved error fails the journey. Native installers, live service credentials and production updates are not exercised by this check.

The packaging ownership regression was reproduced with `evaluate_update_admission`: the ownerless external-update stamp returned no refusal. `test_scientific_maintenance.py` now checks refusal on the real assembled runtime, native provenance preservation/idempotency, foreign-owner/malformed-stamp rejection and the actual native HTTP update handler with process spawning forbidden. Read-only admission checks on both built pins are recorded in `native-update-admission-after.json`; no updater was executed.

## Repeated specialist controls and quick setup

```bash
python3 evals/compatibility/specialist_endurance.py --runtime baseline
python3 evals/compatibility/specialist_endurance.py --runtime candidate
python3 evals/compatibility/quick_setup.py --runtime baseline
python3 evals/compatibility/quick_setup.py --runtime candidate
```

The specialist evaluation uses twelve named definitions in two private homes and six overlapping main/side pairs. It verifies buffered hidden completions, original reports, profile credentials/history, steering and cross-owner stop denial. Eleven runs complete; the final side run is explicitly stopped. Maximum child concurrency is two. `specialist-endurance-history-audit.json` separately checks the real native SQLite parent messages: each completed 42-line report occurs exactly once and no parent rewrite appears. This is bounded Linux terminal evidence, not arbitrary fan-out/platform qualification.

Quick setup exercises menu cancellation, masked Ctrl+C, empty/rejected keys, model-selection cancellation, successful login/model selection and one native chat afterward. Its fixture accepts only the documented read-only verification endpoint and a loopback model response. It never submits a scientific tool or uses production credentials. Configuration assertions use the native reader, preserving YAML comments/flow mappings. Failed driver attempts remain under `history/`: a reused bootstrap initially selected its own older evaluation, prior-turn tool results needed current-turn scoping, and raw Escape was inappropriate for a numbered fallback picker. These observer corrections are not counted as product fixes.

The real pre-fix quick-setup cancellation traceback and two red focused regressions are retained under `history/quick-setup-cancellation-red/`. Only SCI's setup/entry adapters change in that fix; the chat/cache/delegation implementations remain unchanged. The post-setup chat exercises the current entry path on both pins.

Separate `*-quick-setup-cancel-after.json` records repeat the original numbered-fallback terminal reproduction: exit status 0, no traceback, unchanged configuration and no saved key on both pins. The full setup evaluation also leaves the native read-only model metadata probes intact; unsupported Ollama/llama-compatible probe routes receive controlled 404s rather than being treated as scientific operations or application failures.

The setup evaluation now also exercises five standalone `boltzmann-login` outcomes through the native registered command: fresh cancellation, and cancellation/empty/rejected/accepted replacement input with a saved authorized key. Failure/cancellation preserve configuration and the complete credential file; an unrelated fixture credential is checked after success too. The same run then opens the real CLI, renders `/help` and quits, checking that `/resume` remains offered and retired `/history` has no command row. Separate native-component regressions check palette, Tab completion and inline suggestions without mutating Hermes's base command registry. Red evidence remains in `history/standalone-login-red/` and `history/history-command-visibility-red/`.

## Current parity regression pass

The latest feature pass is tracked in [IMPLEMENTATION_PROGRESS.md](IMPLEMENTATION_PROGRESS.md)
and [PARITY_REPORT.md](PARITY_REPORT.md). New focused suites cover reviewed skill publication,
assignment effects, nested specialists, hierarchy packages, Omics creation, model-management
children, queue editing, side snapshots, handoff, output authorization, speech container MIME,
ranked history search and main-model effort persistence.

```bash
python3 evals/compatibility/profile_activation.py --runtime candidate
python3 evals/compatibility/formulation_profiles.py --runtime candidate
python3 evals/compatibility/conversation_endurance.py --runtime candidate
```

On native Windows, using the installed scientific interpreter:

```powershell
& ..\environments\candidate-science-<generation>\Scripts\python.exe .\evals\compatibility\windows_cli.py
```

The Windows journey uses ConPTY, two new profiles and a loopback model. It exercises
chat, side/main switching, A → B → A, new/resume and retained human replies. It writes
only beneath this installation's new data/evidence directories and blocks external HTTP.
Linux results never stand in for this Windows journey. Native-only tests use the canonical
runner on their actual host. Test transports remain outside normal runtime builds.

The running-task menu has its own real native detach check on both POSIX pins:

```bash
python3 evals/compatibility/task_detach.py --runtime baseline
python3 evals/compatibility/task_detach.py --runtime candidate
```

The extended Windows journey also holds one request, chooses Ctrl+C → Background,
observes its single gateway completion and resumes the same retained result. It makes
seven loopback requests in total. No detached request is resubmitted.
