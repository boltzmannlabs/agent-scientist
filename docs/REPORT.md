> Historical qualification report. The current implementation, test results and platform outcomes are in [PARITY_REPORT.md](PARITY_REPORT.md).

# Independent Agent Scientist — verification report

The SCI layer now runs on separately assembled, pinned Hermes runtimes. Real CLI, browser and Electron journeys have been exercised with controlled local model responses. This is a working isolated prototype, **not a fully qualified production replacement**: normal Electron launch on this host still requires sandbox provisioning, and native installers/live private services need separate acceptance.

Everything produced here is under `/home/boltzmann20/storage2/sci-hermes-prototype`. The installed `sci`, live `.sci`/`.hermes`, production credentials and existing repository remotes were not migration targets.

## Architecture delivered

| Component | Owner |
| --- | --- |
| Agent, gateway/session writer, database, compressor, execution backends, native delegation | Pinned official Hermes |
| Boltzmann login, scientific workflows/contracts/validation, bounded receipts, models/account display | `science/boltzmann/` |
| Saved specialists, permissions, source libraries, private capabilities and run records | `science/specialists/` |
| Profile wizard, shared inference policy, Codex credential references, CLI/side/resume/UI adapters | `science/integrations/hermes/` |
| Scientific skills and source-only common skill overlays | `science/skills/`, `distribution/skills/` |
| SCI identity, themes, icons and soul | `distribution/branding/` |
| Assembly, managed builds, qualification and source verification | `distribution/scripts/` |
| Complete SCI browser and generated native desktop workspaces | `ui/` |

The clean official clone has pushing disabled. Runtime assemblies are ignored/generated output. Twenty-one reviewed generic compatibility patches are registered: nineteen for candidate and two additional official RPC backports for the older pin. Each patch has a concrete consumer and removal condition in the patch register. No replacement agent loop, desktop framework or conversation database was introduced.

## Pins and frozen-source gates

| Gate | Baseline | Candidate |
| --- | --- | --- |
| Official release | v0.23.0 | v0.23.1 |
| Commit | `2bd378ed1b8d6bf2192cb26e0a55ff3091e6bd19` | `3b421578588243f920886e6fe79a6faa87ea026e` |
| Complete packaged SCI compatibility suite | **373 passed**, 0 failed | **373 passed**, 0 failed |
| Selected native regressions | **525 passed**, 0 failed | **525 passed**, 0 failed |
| Fresh archived-source assembly | **23,219 source files identical** | **24,250 source files identical** |

The candidate remains selected. The final Python input fingerprint is `a8467cf239dabd58918cb3283fdb9b8ab8037f1c2a1abf14156243cda045680b`. Both fresh builds have owned-source fingerprint `cde00721e5a281f842af9ddab27e850846be6452b2d8073148c24a1af860eaab`. Python tests use native `scripts/run_tests.sh`, isolated temporary profile homes and blocked/controlled external transports. The selected native suite covers touched interfaces, registry/discovery dispatch, resume, deadlines, provider resolution, authentication, effective configuration and gateway/RPC behavior. It is not the entire upstream repository suite. Standalone application/evaluation journeys have their own evidence; they are not counted as pytest cases.

| Final Python run | Run ID | Files | Passed |
| --- | --- | --- | --- |
| Baseline SCI | `a397ea130ff2` | 47 | 373 |
| Candidate SCI | `4a801208fa32` | 47 | 373 |
| Baseline selected native | `b951ea11820e` | 31 | 525 |
| Candidate selected native | `3e638bf4b48e` | 31 | 525 |

Source/test/patch fingerprints and run IDs accompany the logs. A source change during a run invalidates that qualification even when its test cases pass. Earlier failed/stale runs remain in evidence; their counts must not be used to qualify newer code.

## Application checks

- **Fresh CLI:** an empty prototype home opens normally, exposes management/capability commands, and keeps Boltzmann locked without creating a credential file. No existing login is imported.
- **Fresh source installation:** a second workspace started with no build/environment output or private state. The new installer completed real CLI and web builds. One controlled CLI request and two browser model requests succeeded. Browser chat, eight pages, scientific profile creation and rejected-login display passed. The first attempts exposed cache creation and dependency-inventory defects; corrected retries passed and retained the failed journals.
- **Boltzmann models:** all four aliases complete native CLI requests against controlled authentication/model transports. Another provider → Boltzmann switching displays returned credits. A separate `/usage` response reads the account snapshot from the owning gateway. No local pricing or credit-deduction client is present.
- **Shared LLM library:** actual A → B → A requests resolve a shared custom provider while retaining per-profile model choices. Reviewed removal/reference resolution/re-addition is tested. Research-service credentials remain separate.
- **Codex:** actual native Responses requests use a fake external credential file across rotation and profile round trips. SCI stores a reviewed reference, not copies of rotating tokens. File reuse does not claim OS-keychain access.
- **Specialists:** actual CLI → discovery bridge → saved specialist → approved file → original report delivery passes, with a persisted run. The same journey passes after installing a reviewed specialist package, without manually adding its dispatch toolset. Private capability execution, instructions, source references, grants, revisions and destination review have focused coverage.
- **Concurrent specialist controls:** real main/side children run simultaneously. Cross-conversation stop is rejected, main steering reaches its child, and the side composer stops its own child. Seven controlled requests produce durable `completed` and `interrupted` outcomes; side control results stay in the side transcript.
- **Live context shrink:** twelve ordinary turns on a controlled 131,072-token window switch to a controlled 65,536-token window. Native compression runs once, preserves the specimen identifier and continues within the smaller input/output budget. Pre-compression instructions remain byte-identical. Native read-only resume projection retains all twelve unique batches without duplicate display entries; the smaller active model context preserves role alternation.
- **Profiles:** native transactional creation, update recovery, copied/new credentials, selected skills/modules, workspace/history separation and direct activation are exercised. Nested `sci-prototype` commands retain the current prototype profile; they do not fall back to the installed SCI.
- **Actual terminal profile authoring:** both pinned CLIs pass creation cancellation, bounded Select all/Clear selection/individual choices, reference-only local sources, actual launcher activation, update preselection/cancellation/save and main → created profile → main history restoration. The same panels pass explicit existing Boltzmann-key copying, masked new-key entry, HTTP 503 → explicit retry, HTTP 401 → another credential, removal of tools after rejection, and cancellation of a rejected replacement with bytewise preservation. Each pin used five controlled model requests and nine loopback authentication checks. Eleven checks passed; no production job or deduction ran. A native comment-only `.env` is preserved without misreporting it as copied LLM credentials. The complete scientific policy is asserted in both the new profile's persona and its actual model request.
- **Main/side:** actual concurrent multi-turn chat, a 300-line transcript with head/tail scrolling, parent completion buffered while side is visible, profile isolation, A → B → A restoration and saved side context pass. The final journey made 13 controlled model requests.
- **Interactive prompts, copy, paste and images:** both pinned CLIs pass masked Boltzmann-login cancellation, main/side tool clarification, actual SGR drag selection, OSC52 capture and Ctrl+C selection copy, multiline bracketed paste, exact PNG transfer through `/btw`, and isolated main continuation. Each journey used ten controlled requests. No OS clipboard was changed. Pending side images are forwarded to native chat once; image-only input and main-attachment preservation have regression coverage.
- **Resume/export:** retained human messages are shown without replaying tool activity. Human-only Markdown export reads retained native history and is available in main/side views.
- **Browser:** type checking, both pinned builds and 366 tests across 61 files pass. All 21 registered SCI pages pass read-only navigation on both native backends, waiting for loading views to finish. The actual System view displays SCI and Hermes versions separately and refuses in-place runtime updates; the bundled manual deep-links at `/manual` without a remote dependency. The earlier interactive chat/profile-creation journeys remain separate evidence. Initial session-store initialization errors recover after gateway startup.
- **Bounded conversation endurance:** both pins complete 57 controlled requests across seven profile visits and three A→B→A round trips. Each returns 3,420 transcript lines. System prompts, tool schemas and prior request prefixes remain byte-identical within each of the four main/side conversations. After `/new now`, actual `/resume` restores every retained main user message and each reply's head/tail, excludes side messages and continues with the same cached prefix. The native database contains exactly one copy of each of 17 retained main user/reply pairs. No production account or scientific operation is involved.
- **Normal fresh dashboard handoff:** the current separate ordinary home, with no transport overrides or imported credentials, renders all 21 registered pages with no JavaScript errors or unresolved API failures after native owner initialization (`handoff-v5-browser.json`). The previous eight-page handoff and its initial session-store 503 recovery remain recorded in `history/handoff-native-owner-startup/` and `handoff-browser.json`. Neither recovery required a model request, scientific job or second database writer.
- **Desktop:** both pinned native renderers build and pass 20 focused tests each. Actual Electron chat, reload/context restoration and scientific search pass under private Xvfb. SCI's terminal-only authoring/view commands stay marked as terminal commands.
- **Science state:** bounded receipts, migration/interruption recovery, capacity reservations, active/unknown job protection and retention are covered with controlled upload/status responses. Foreground polling has a session/profile-scoped rolling panel. The current SCI policy of no automatic detached scientific monitor/continuation is preserved.
- **Scientific HTTP/tool wire path:** the registered native dispatcher completes upload → receipt reservation → one submission ID → confirmed terminal status → artifact download against a loopback-only API fixture on both pins. Profile B cannot use A's authorization; returning to A preserves authorization, unrelated state and retained receipts. Fixture artifacts are explicitly labeled non-scientific. There were no production uploads/jobs, model calls or credit deductions in this evaluation.
- **Maintenance ownership:** actual CLI data-only dry-runs target each independent desktop directory and preserve its witness files. Code/GUI uninstall dry-runs are refused by native sealed ownership before removal. No destructive operation was executed. A temporary-directory regression reproduces the former foreign-desktop cleanup plan and verifies the explicit override; profile A/B/A launcher paths remain separate.
- **Skills:** all 91 source skill names are represented in both assemblies. Shared names use current Hermes versions; 24 missing source-only skills were added with their resources. Fresh homes receive intended defaults without copying private user state.
- **PubMed connection:** a real initialize/tools-list handshake returned twelve definitions without credentials. No research tool was executed, and discovery did not change the explicit execution allowlists.
- **ToolUniverse connection:** a fresh PM-managed install and real initialize/tools-list handshake returned `list_tools`, `grep_tools`, `get_tool_info`, `find_tools` and `execute_tool`. No scientific tool was executed and no credentials were used.
- **Private gateway reachability:** an unauthenticated `GET /v1/models` reached `100.87.197.84:8010` and returned HTTP 401. This confirms reachability and a protected endpoint from this machine; it does not verify a user's authorization, model metadata or model execution.

## Defects corrected during this audit

1. Independent main/side viewers now own separate native event queues; a side response cannot consume the parent's completion.
2. Side stream/tool rendering is scoped to its view. Scroll/copy/close controls are registered on the side surface.
3. Native discovered tool dispatch now carries a context-local live caller. Saved specialists receive the actual parent agent through the tool bridge; concurrent/nested callers remain separate.
4. Boltzmann asynchronous client conversion retains authorization/response normalization. Credit presentation follows the actual request provider, and `/usage` reads the gateway-owned snapshot.
5. Shared provider definitions reach effective native session configuration without changing frozen worker snapshots or breaking last-known-good configuration recovery.
6. Profiles receive selected theme resources, preserve the native profile named `main`, reject unsafe linked skill resources, and recover interrupted launches without replaying uncertain saved messages.
7. The older desktop build retains its npm lock and the candidate its pnpm tree. Mixing those dependency trees caused a real desktop render loop; the corrected older build passes the application journey.
8. Desktop renderer and Electron main now use the prepared branded workspace. SCI identity, scientific navigation and placeholder icons reach the built application.
9. Source drift was reviewed read-only. The coupled PepPatch contract/validator/docs additions and matching ZIP test expectation were included; readable contract documentation was regenerated and checked.
10. The native gateway-store read allowlist now exposes the existing prompt-refresh epoch getter. It reads the owning profile without a local writer, preserves default cached prefixes, and observes explicit operator requests.
11. Ready specialist packages now enable the same next-conversation dispatch surface as wizard-created specialists. The owner alone changes; private credentials and the current conversation remain separate.
12. Recovery/setup instructions now use the independent launcher/home. Normal Electron startup reports the observed sandbox prerequisite clearly.
13. Specialist permission proxies now retain exact native parent ancestry. This restores authorized stop/steer without granting a sibling conversation control. Side input dispatch accepts runtime specialist controls and routes their results to that side's transcript.
14. Fresh reference cloning now verifies exact pins and checks out the selected commit before publishing a clean reference. Existing reference files are preserved; bad pins, links and interrupted staging are handled without resetting another checkout.
15. Fresh assembly creates its output/cache/evidence directories. Dependency inventory reads only the selected interpreter's installed site-packages, excluding source-only distribution metadata. The science environment records its upstream commit and lock digest; foreign/stale interpreter selection is rejected.
16. Launcher initialization checks linked files/themes before any write, selects the runtime independently of profile names, and preserves host scientific tools on PATH without inheriting host API keys as profile credentials. Shell/PowerShell/CMD installation entry points preserve independent paths and per-attempt journals.
17. Login UI/API results now reflect the current verification attempt. A rejected replacement key preserves the previous saved credential but cannot produce a successful onboarding result. CLI failure/cancellation and two-profile REST/RPC state preservation are tested; desktop/browser remove stale success notices and clear entered keys.
18. Desktop launch resolves native Linux/Windows/macOS Electron layouts and uses Windows directory junctions for dependency trees. Current Linux linking/build/chat checks pass; the Windows/macOS mechanisms remain subject to native-host qualification.
19. Side key handlers now bind Hermes's native transcript sink. The obsolete second context variable and unused print wrapper were removed. A native clarification summary that previously painted into main is now owned by side.
20. Side mouse support now reaches both the application and the renderer's captured filter. It follows view visibility, preserving main's native behavior. Real terminal drag-copy and Ctrl+C selection copy now pass.
21. Side turns pass their captured attachments into native image routing and consume them once. Explicit `/btw` transfers main's selected attachments; hotkey view switches keep ownership unchanged. Image-only side input is accepted.
22. Native Python desktop-data lookup now honors Electron's existing explicit override. The wrapper binds it to the owning profile and rejects linked desktop destinations, preventing cleanup plans from including another installation's desktop state. The native sealed ownership gate remains intact.
23. Profile capability sections reuse the existing searchable four-item selector. Rendering the entire skill catalog had hidden the native panel's question and selected count. Descriptions, pagination and whole-section selection semantics now remain visible.
24. Profile editing no longer preselects disabled MCP connections or the always-installed Boltzmann connector merely because its management commands are installed. Existing selected execution packages remain selected.
25. Profile creation validates names/existing destinations before asking for capabilities. Updating an unknown profile now reports a clear error instead of raising an uncaught `StopIteration`.
26. Optional profile/specialist input accepts native Hermes's explicit skipped answer (`null`) as blank. A cancelled or timed-out prompt still cannot count as an answer or approval.
27. Creation's Activate now action maps a native profile named `main` to `profile:main`, preserving the separate root `main` alias.
28. Failed read-only credential verification now retains the reviewed profile draft and offers explicit retry, another credential, removal of Boltzmann tools or cancellation. Filesystem/configuration failures do not masquerade as authentication failures. Authorized profiles can choose a replacement key during editing; rejected replacements preserve their saved state.
29. Existing-key copying snapshots the explicitly reviewed source key, so rotation during review cannot silently copy another key. Cross-profile editing derives model requirements from the destination profile. Permission review names the selected integrations and scopes without printing secrets or losing scope text to terminal markup.
30. New scientific profiles receive the full distribution-owned scientific persona and execution policy. They do not copy another profile's private persona. Updates preserve the destination's existing persona and current conversation snapshot.
31. A real fast-selection journey exposed a native history initialization race: `state.db` existed while `idx_messages_session` was not yet created. The SCI view adapter now retries SELECTs briefly on the same read-only connection, allowing the native owner to finish. Persistent/unreadable history keeps the current profile and reports a remedy; it never becomes an empty-history fallback or a second database writer.
32. Cancelling activation after a successful save now says that the profile remains saved. It does not misleadingly report that creation was cancelled.

33. Editing a native profile without science-selection metadata now preselects its effective scientific skills, including CLI exclusions. An explicitly empty science selection remains empty. Selecting a previously CLI-disabled skill actually enables it there while preserving unrelated settings and other platforms’ exclusions.
34. MCP replacement keys and disabled connections require a native handshake before saving. Both `${VAR}` and Cursor `${env:VAR}` credential references are recognized; workspace/context placeholders are not copied as secrets. Unchanged saved connections can be retained without falsely claiming a connectivity test.
35. MCP setup failures retain the profile draft and offer retry, another credential, removal or cancellation. Reconnecting preselects the existing explicit tool allowlist; an empty choice prompts again. Newly discovered tools are not implicitly allowed. Approved managed downloads are explicitly retained on cancellation.
36. A real native handshake exposed a second credential bug: a failed replacement-key probe could reconnect using the old saved key and report success. Generic patch 0021 freezes only standalone setup probes. Normal live connections still reload saved credentials/endpoints. Loopback checks reproduce rejection, cancellation, removal, corrected credentials, empty-selection recovery and A→B→A isolation without executing research tools.

37. Editing an already enabled destination plugin now retains its custom settings, permissions and private credentials after explicit review. This is labeled as preserved configuration, not fresh authentication; no credential is recopied or disclosed.
38. New approved plugins use their actual registered toolsets and declared capability grants. Already installed user code is linked into the destination rather than saving a plugin name whose code is unavailable there. Code reuse is explicitly reviewed; credentials and settings remain separate. CLI and browser creation use the same check. Failed update publication rolls back only links created by that attempt, and linked-parent escapes are rejected.
39. New science/private-specialist workspaces explicitly turn off automatic Docker host-CWD mounting. Existing limits/image/network settings are retained, while parent writable mounts, arbitrary command arguments, credential forwarding and shared container identity are removed.
40. Docker profile creation verifies daemon/image metadata before publication and pins the cached image identity. Missing images require explicit download approval inside the CLI wizard. Failed setup retains the draft; Ctrl+C/Ctrl+Q cancel only the owned download client and keep the CLI open. Partial cached layers may remain. Images declaring implicit volumes are refused, matching the existing SCI boundary.
41. Both pins pass real native terminal-tool execution in two fresh Docker containers using the cached official sandbox image. A→B→A file separation, absent parent credential/mount, exact image and profile-owned writable binds are inspected. Both owned containers are removed. No image pull, model request or scientific job runs in that evaluation.
42. Controlled managed-dependency failures verify consent-before-install, retry/removal without repeating profile selections, retained partial-download evidence and refusal to publish a broken MCP connection. A real terminal download-cancellation journey separately checks that the composer remains usable and no profile/key is published.
43. The local manual moves to the SCI-owned `/manual` route. The previous `/docs` deep link collided with the native FastAPI Swagger page and fetched CDN assets instead of the bundled instructions. Native API documentation remains unchanged.
44. The retained browser now uses the SCI plugin's distribution-status/refusal endpoints instead of missing legacy `/api/sci/update` routes. Status checks do not run Git, download releases or claim an unconfigured feed is current. In-place updates are refused without spawning a process.
45. The browser's API boundary adapts native `hermes_home` and version fields, and treats this assembled runtime as distribution-managed. The System card shows SCI's distribution version and the separate Hermes runtime version. No new Hermes patch was needed.
46. Native updater admission now enforces that ownership too. The native stamp's empty `distribution` field had admitted in-place updates despite `updateMechanism: external`. SCI assembly now atomically publishes the native stamp with `distribution: sci-distribution`; the CLI admission gate and native HTTP handler refuse before launching an update. Other provenance fields remain unchanged, and another distribution's owner is never overwritten.
47. Standalone quick setup now catches Ctrl+C/EOF from its masked key prompt and exits with a clear cancellation message. The actual pre-fix terminal run printed a traceback and ended on an unhandled interrupt; the key/configuration remained intact. A/B/A cancellation tests also preserve existing credentials byte for byte.
48. Failed key verification now reaches the command's nonzero exit status. Cancelling model selection after successful verification explicitly reports that the login was saved and the previous model choice retained, rather than announcing complete model setup. The native agent loop and model-provider authentication implementation are unchanged.
49. The public standalone `boltzmann-login` handler now has the same clean cancellation and failure exit behavior. It previously let prompt interruption escape and reported rejected authentication with a success exit status. Actual registered-command tests cover fresh cancellation and existing-key cancellation, empty/rejected input and successful verification; working authorization and unrelated credentials remain intact.
50. SCI's retired `/history` command is no longer offered by inherited help, palette or completion. The existing native `_command_available` hook supplies the instance-local filter; no global registry is changed. Native Hermes keeps its command, SCI keeps full `/resume`, and directly typed legacy requests receive the existing guidance.

## Boundaries and remaining acceptance

- **Normal Linux desktop launch:** this host fails both Chromium sandbox probes. The launcher does not silently disable its sandbox or change host security settings. See [desktop setup](DESKTOP.md). The test display's override is limited to qualification.
- **Installers/platforms:** the one-command source installer is implemented and its Linux CLI/web cold-start/recovery journey passes. No signed Windows/macOS installers, native Windows process-topology result, remote backend acceptance or production update feed is claimed here. The identified Windows test host's TCP port 22 timed out; no credentials were sent or remote files changed.
- **Live science/services:** no production scientific job, real upload or real model-credit deduction was submitted. Actual private endpoint metadata, credentials and approved scientific input/output workflows need deployment acceptance. PubMed's public handshake is verified separately; it does not certify scientific execution or future service uptime.
- **Endurance:** bounded concurrent-child controls, context shrink and the 57-request main/side/profile/resume journey pass. Extended multi-specialist UI, terminal-specific image/paste/clarification/copy behavior and very long compressed sessions still need platform endurance checks.
- **Legacy data:** migration is an explicit copy-only rehearsal. Nothing automatically imports live profiles, histories, credentials or unresolved jobs.

The extraction checkout still has its recorded HEAD. Concurrent uncommitted source edits were observed; unchanged source worktree status is not claimed. The installed launcher digest remains unchanged, the official reference is clean/push-disabled, and the distribution has no remote. No commit, Git push, publication or production deployment was performed.

## Start and inspect evidence

```bash
cd /home/boltzmann20/storage2/sci-hermes-prototype/distribution
./bin/sci-prototype --cli
```

Use `/boltzmann_login` or `/login` in this independent home. See [the walkthrough](QUICK_START.md), [feature ledger](FEATURE_PARITY.md), [testing commands](TESTING.md) and [upgrade procedure](UPGRADES.md).

The fresh review dashboard is running at `http://127.0.0.1:19368`, using `../data/handoff-20261113-v5/candidate`. To use that same home from a terminal, run `./bin/sci-prototype --state-set handoff-20261113-v5 --cli`. Older running prototype views and their homes were preserved.

Evidence is in `../evidence/`: `*-full-compatibility.{json,log}`, `*-upstream-compatibility.{json,log}`, `fresh-assembly-check.json`, `boltzmann-chat-smoke.json`, `boltzmann-model-switch-smoke.json`, `interactive-smoke.json`, `specialist-cli-smoke.json`, `specialist-controls-smoke.json`, `compression-cli-smoke.json`, `compressed-history-readback.json`, `cold-cli-smoke.json`, `pubmed-live-handshake.json`, `tooluniverse-live-handshake.json`, `private-gateway-reachability.json`, `browser-smoke.json`, both `*-desktop-chat-smoke.json` files and `final-protected-boundaries.json`. `final-qualification.json` ties the final Python gates to one input fingerprint.

`fresh-install-rehearsal.json` records the independent cold workspace, retained failed/successful installation attempts, real CLI chat, and browser results. `windows-prototype-access.json` records the connection limitation. `reviewed-source-drift-current.json` confirms that the reviewed scientific contract/validator drift still matches the read-only extraction source.

`baseline-interaction-smoke.json` and `candidate-interaction-smoke.json` contain the real modal/mouse/paste/image journeys. `*-scientific-wire.json` contains the loopback registered-tool HTTP proof. `maintenance-cli-proof.json` records read-only maintenance checks on both pins. Red regressions and exploratory harness failures are retained separately; their counts do not qualify the final code.

Both `*-profile-wizard-smoke.json`, `*-mcp-profile-setup.json` files record eleven successful actual terminal checks. Exploratory driver failures are retained under `evidence/history/`: the original unbounded panel exposed a product defect; later driver corrections used native Ctrl+C cancellation, `hermes_yaml` instead of a JSON/PyYAML assumption, a composer-readiness wait, and a credential-content check that accepts native comment-only environment files. Numeric modal selection now waits for the actual native acknowledgement. That faster path exposed the genuine history/index initialization race, reproduced independently with controlled native SQLite schema completion.

## Files changed in the latest credential/readiness audit

- `science/boltzmann/authentication.py`, `profiles.py`: distinguish pre-publication credential verification failures and use the distribution-owned persona for new scientific profiles.
- `science/integrations/hermes/host.py`: resolve the distribution's scientific persona at the host boundary.
- `science/integrations/hermes/cli_layer/profile_credentials.py`, `wizards.py`: reviewed key snapshots, destination-specific credential choices, retained drafts/recovery, clear scope review and truthful post-save cancellation. Source selection is extracted into its own function.
- `science/integrations/hermes/cli_layer/views.py`, `cli.py`: bounded history-schema readiness on one native reader and visible activation errors with no profile handoff or history loss.
- `tests/plugins/test_scientific_profile_credentials.py`, `test_scientific_view_readiness.py`, and `test_scientific_profiles.py`: rejection recovery, bytewise preservation, profile scope, key rotation, persona inheritance and read-only initialization regressions.
- `distribution/scripts/profile_wizard_smoke.py`: actual model-prompt persona checks and all four credential-failure choices on both pins. No core patch was added.

## Files changed in the latest profile-authoring audit

- `science/integrations/hermes/cli_layer/wizards.py`: reuse bounded selectors/descriptions, validate targets early, preserve native blank answers and disambiguate creation activation.
- `science/integrations/hermes/cli_layer/service_wizard.py`: preselect enabled capabilities rather than disabled connections or management-only infrastructure.
- `science/integrations/hermes/cli_layer/specialist_editor_state.py`: accept an explicit native skipped answer for optional fields while preserving cancellation.
- `tests/plugins/test_scientific_views.py`: large-catalog selection invariants, service preselection, invalid-target handling, skipped/cancelled inputs and native-main activation regressions.
- `distribution/scripts/profile_wizard_smoke.py`: actual CLI/wrapper creation, updating, activation, history separation and controlled credential authoring on both pins. No core patch was added for this audit.

## Files changed in the plugin/environment audit

- `science/boltzmann/profile_plugins.py`, `profiles.py`, `profile_api.py`, and CLI `service_wizard.py`: preserve destination plugin settings, review actual native toolsets/capabilities, reuse approved installed user code, and roll back newly created links on failed publication. Windows links use the native junction mechanism; real Windows qualification is still required.
- `science/boltzmann/profile_environment.py`, `services.py`, `profiles.py`, CLI `environment_wizard.py`, `wizards.py`, `cli.py`, `specialist_private_setup.py`: verify cached Docker metadata, disable inherited automatic mounts, pin the image and keep consent/cancellation inside setup. Failed private-home preflight creates no capability directory.
- `test_scientific_plugin_preservation.py`, `test_scientific_plugin_reuse.py`, `test_scientific_environment_setup.py`, `test_scientific_environment_recovery.py`, `test_scientific_dependency_setup.py`: native A/B/A execution, CLI/browser reuse, rollback, mount policy, real offline client failure/cancellation, and managed setup recovery.
- `evals/compatibility/docker_profile_execution.py`: actual registered native terminal-tool execution, container inspection and exact owned-container cleanup. Its direct SDK log retains the native logical-container-CWD warning; execution/isolation assertions pass.
- `distribution/scripts/environment_cancel_smoke.py`: actual terminal approval, live owned download client, Ctrl+C cancellation and an unchanged usable CLI. Downloads are simulated offline; no real image is pulled.

## Files changed in the native-default/MCP audit

- `science/boltzmann/profile_skills.py`, `profiles.py`, CLI `wizards.py`: preserve native effective skill defaults and explicit empty selections; apply CLI selections without changing other platforms’ exclusions or unrelated settings.
- `science/boltzmann/services.py`, CLI `service_wizard.py`, `mcp_wizard.py`, `profile_credentials.py`: native credential-reference parsing, replacement-key validation, exact current-tool review, retained-draft recovery and truthful unchanged-connection review.
- `distribution/patches/0021-mcp-probe-configuration-snapshot.patch`: a standalone native setup probe cannot replace the reviewed key/URL with a different saved definition during reconnect. Normal long-lived refresh remains enabled.
- `test_scientific_profile_defaults.py`, `test_scientific_service_recovery.py`, `test_scientific_mcp_snapshot.py`: focused native-policy, typed/untyped failure recovery and probe/rebind invariants.
- `evals/compatibility/mcp_profile_setup.py`: real native loopback handshakes, rejected credentials, cancellation/removal, empty selections, reviewed allowlists, scoped discovery receipts and A→B→A.
- `distribution/scripts/test.py`: expanded selected native MCP configuration, redaction, login-window and reconnect regressions. The current full CLI wizard journey was rerun on both pins.

## Files changed in the latest interaction/ownership audit

- `science/integrations/hermes/cli_layer/{cli,side_view,side_session,side_surface}.py`: one native transcript sink, application/renderer mouse filters, explicit image transfer, one-time pending-image consumption and image-only input. Removed unused duplicate output machinery.
- `tests/plugins/test_scientific_side_rendering.py`, `test_scientific_views.py`, `test_scientific_launch_recovery.py`, `test_scientific_maintenance.py`: red-before/green-after ownership, mouse, image and cleanup-plan invariants with temporary homes.
- `distribution/scripts/interaction_smoke.py`: actual masked input, native clarification, SGR selection, captured OSC52, multiline paste, image wire bytes and isolated continuation.
- `evals/compatibility/boltzmann_wire.py`: actual registered-tool upload/submission/status/download calls against a loopback fixture, with authorization and receipt checks across profiles.
- `distribution/patches/0020-desktop-user-data-ownership.patch` and `launch.py`: reuse the existing Electron data override in Python and bind it to the selected independent profile. No new core scientific branch or replacement uninstaller.
- `test.py`: selected native regressions now include GUI-data, data-uninstall, steward and retained-user-data contracts. Documentation and source package are refreshed after the final gates.

## Files changed in the latest installer/login audit

- `distribution/scripts/bootstrap.py`, `assemble.py`, `patches.py`, `build.py`, `dependencies.py`: transactional reference preparation, fresh directories, isolated installed-package inventory and dependency provenance.
- `distribution/scripts/install.py`, root `install-prototype.sh` / `install-prototype.ps1`, `bin/sci-prototype` / `.cmd`: independent installation entry points, failure/retry journals and local launchers.
- `distribution/scripts/launch.py`: linked-path guards, correct runtime/profile selection, private interpreter validation and host-tool PATH preservation.
- `science/boltzmann/onboarding.py`, SCI CLI login/setup, `rpc.py`, and dashboard/desktop login components: consistent current-attempt results and preserved previous credentials on rejection/cancellation.
- `distribution/scripts/desktop.py` / `desktop_paths.py`: native executable layouts and owning-workspace dependency links.
- `distribution/scripts/browser_smoke.py`, `ui/web/*smoke.mjs`, `evidence-paths.mjs` and `bridge-audit.mjs`: independent evidence paths, controlled login failure and actual installed-browser checks.
- `test_scientific_reference_bootstrap.py`, `test_scientific_installer.py`, `test_scientific_dependency_inventory.py`, `test_scientific_desktop_paths.py`, and extensions to launch/UI/view/desktop component tests: real temporary repositories/filesystems, rejection recovery and profile separation.
- `verify.py` / `test.py` and installation/testing/parity/status reports: expanded input fingerprints and accurate new-workspace/protected-launcher claims.

## Files changed in the latest controls/context audit

- `science/specialists/runtime.py`: preserve the permission proxy's exact native parent ancestry for stop/steer authorization.
- `science/integrations/hermes/cli_layer/cli.py`: dispatch side-owned specialist controls and display their results inside the side transcript.
- `tests/plugins/test_scientific_specialists.py` and `test_scientific_views.py`: native ancestry/sibling rejection and side-control dispatch regressions.
- `distribution/scripts/specialist_controls_smoke.py` and `compression_cli_smoke.py`: actual CLI/gateway/file-tool/control and model-switch/compression journeys.
- `docs/REPORT.md`, `FEATURE_PARITY.md`, `TESTING.md` and `MIGRATION_STATUS.md`: evidence, commands, source fingerprints and explicit remaining acceptance.

An attempted parallel verification run exposed shared `--basetemp` interference in the qualification wrapper. That optimization was removed. The final canonical runs serialize files inside each run, use separate run directories, and all four passed. Earlier affected evidence was archived, not counted as a product failure or erased.

## Files changed in the dashboard-contract/endurance audit

- `science/integrations/hermes/dashboard/plugin_api.py`: read-only distribution identity/update status and an explicit no-process update refusal, under native dashboard authentication.
- `ui/web/src/lib/distribution-api.ts`, `api.ts`, `components/SystemVersionDetails.tsx`, and `pages/SystemPage.tsx`: native field adaptation, separate version display, managed-update presentation and safe API paths.
- `ui/web/src/App.tsx`, `lib/resolve-page-title.ts`, and `assets/manual.md`: local `/manual` routing, title/layout and the independent upgrade instructions.
- `tests/plugins/test_scientific_ui_api.py`, `ui/web/src/lib/distribution-api.test.ts`: profile-scoped state preservation, no command execution and native-to-SCI response contracts. The API test was red on the missing endpoint before the fix.
- `evals/compatibility/conversation_endurance.py`, `dashboard_navigation.py`, `dashboard_navigation.mjs`: native CLI/cache/history endurance and all registered browser pages. Their results are separate from unit-test counts. No core patch, scientific contract, model billing, credential handler or agent-loop change was made.

## Files changed in the packaging ownership audit

- `distribution/scripts/package_metadata.py`: atomically set SCI ownership in the native install stamp, retaining other producer fields and refusing foreign owners, symlinks and invalid stamps.
- `distribution/scripts/build.py`: run the native stamp producer in owned staging, add SCI ownership, and publish the completed stamp atomically. A build never publishes an ownerless intermediate stamp.
- `tests/plugins/test_scientific_maintenance.py`: reproduced the updater admission gap, then verified real built-runtime/native HTTP refusal, preserved provenance, repeatability and refusal to overwrite another owner. No updater process was started.
- `docs/UPGRADES.md`, `QUICK_START.md` and `TESTING.md`: explain the enforced rebuild path. Native CLI/API checks now enforce the same update policy as the SCI browser. No additional Hermes patch was required.

## Files changed in the extended specialist/onboarding audit

- `science/integrations/hermes/cli_layer/setup.py`, `entry.py`: clean interruption handling, truthful saved-login/model-cancel messages and propagation of setup failure exit status.
- `tests/plugins/test_scientific_launch_recovery.py`: two focused invariants, red before the change and green after, covering profile credential preservation and retained verified login/model selection.
- `evals/compatibility/specialist_endurance.py`: twelve actual named runs in six overlapping main/side pairs per pin, using native delegation and file execution, ownership rejection, steering, buffered exact completion and one explicit stop. Maximum observed child concurrency is two. No concurrency policy was changed.
- `evals/compatibility/quick_setup.py`: six actual terminal setup outcomes per pin and a subsequent native chat using the saved Boltzmann profile authorization/model. All network responses are loopback fixtures.
- `specialist-endurance-history-audit.json` verifies eleven completed reports per pin, 42 lines each, saved exactly once in the native parent histories. Parent rewrites are absent; model/provider details and the interrupted outcome remain recorded. No production scientific job or credit deduction occurred.
- The original numbered-fallback prompt reproduction now exits 0 without a traceback on both pins (`*-quick-setup-cancel-after.json`), retaining the configuration byte for byte and creating no credential file.

## Files changed in the standalone command audit

- `science/integrations/hermes/plugin.py`: use the structured authentication result in the registered standalone command, handle prompt cancellation and propagate failure as exit status 1.
- `science/integrations/hermes/cli_layer/cli.py`: hide retired `/history` through the native command-visibility hook, retaining normal native behavior for every other command and for the base CLI.
- `tests/plugins/test_scientific_auth.py`: two red-before/green-after invariants for A/B/A cancellation preservation and rejected replacement status/authorization/unrelated state.
- `tests/plugins/test_scientific_command_surface.py`: native versus SCI completion, suggestions and palette isolation, plus legacy `/resume` guidance. This regression was red on the inherited command list.
- `evals/compatibility/quick_setup.py`: five actual registered standalone-login cases in addition to the six setup cases, followed by chat and real CLI help/quit. No production account or scientific job participates. No new runtime patch is added.
