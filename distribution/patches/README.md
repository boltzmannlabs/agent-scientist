# Compatibility patch register

All patches are applied only to disposable assemblies. Scientific business logic remains in owned packages. Candidate applies the registered generic patch series; baseline additionally applies 0013/0014 for its missing public RPC surface and 0034 for its older history-query signature. The backport is official Hermes code, not a second SCI RPC framework. Patches 0022/0023 adapt SCI context budgeting; 0024 aligns two native regression expectations with those intentional behavior changes.

`patches.py` records each applied source/hash and verifies the complete ordered series in scratch space. Later patches can extend an earlier seam. A failed application or changed hash stops assembly. Baseline/candidate variants are explicit and selected by the pin when native context differs. `verify.py` checks the original tree for modifications outside the declared patch footprint.

| Patch | Interface and concrete consumer | Verification | Removal condition |
| --- | --- | --- | --- |
| 0001 Complete human resume | Opt-in unlimited recap and separate tool/event visibility. Consumer: Complete saved human transcript renderer. | resume suite + native resume regressions | Equivalent supported native transcript renderer/configuration |
| 0002 Distribution banner identity | Reads existing skin branding instead of a fixed product/publisher. Consumer: SCI CLI identity. | banner regressions + real PTY | Native distribution identity support |
| 0003 Plugin transport deadlines | Exposes existing registry timeout ownership through plugin registration; resolves bridged tools. Consumer: Boltzmann interruptible status polling. | deadline + sequential dispatch suites | Native transport-owned plugin deadlines |
| 0004 CLI constructor factory | Scoped construction hook; optional unconfigured startup mode. Consumer: SCI CLI subclass and login-first setup. | real CLI/profile/PTY journeys | Supported native distribution CLI factory |
| 0005 Transcript print routing | Context-scoped renderer sink without replacing native output modules. Consumer: Independent side-view painting. | side rendering tests + concurrent PTY | Native scoped transcript sinks |
| 0006 Profile staging extension | Pre-publication callback on native profile creation. Consumer: Transactional science profile initialization. | profile publication/update/recovery suites | Native profile template/staging extension |
| 0007 Scoped child construction | Generic child factory/execution scope around existing delegation. Consumer: Private saved specialists with owner authentication. | real child/private execution tests | Equivalent native delegated execution scope |
| 0008 Read-only skill preloading | Allows instruction reads without setup side effects. Consumer: Frozen specialist skill preparation. | authoring/skill preload invariants | Supported native no-setup skill read |
| 0009 Desktop onboarding contribution | Generic provider-choice/header extension with native fallback. Consumer: Boltzmann-first SCI onboarding. | desktop onboarding tests + actual Electron | Native provider onboarding contribution |
| 0010 Authoritative provider readiness | An overridden empty credential result stays unavailable. Consumer: Profile-authorized scientific model provider. | discovery/auth/runtime tests | Native authoritative provider-secret readiness |
| 0011 Inference library policy | Optional entry-point SPI for library views, publish and access checks. Consumer: SCI LLM-only sharing; no scientific secret inheritance. | shared model lifecycle + real A/B/A custom-provider requests | Native shared inference-library extension |
| 0012 External credential ownership | Generic login/credential/runtime/before-request callbacks. Consumer: Reviewed rotating Codex file references. | controlled validation/rotation + actual native Responses path | Native externally owned credential reference support |
| 0013 Older-pin official plugin RPC backport | Official candidate RPC and hosted-scope lifecycle implementation. Consumer: Same plugin RPC consumer on the older selected release. | native RPC + hosted-plugin scope tests | Already absent on candidate; remove when oldest supported pin has RPC |
| 0014 Older-pin executable RPC example | Official RPC example used by native regression tests. Consumer: Baseline RPC documentation/test parity. | native RPC executable documentation tests | Already absent on candidate; remove with older-pin RPC backport |
| 0015 Effective model library view | Applies the inference SPI to the live effective reader; keeps frozen worker snapshots intact. Consumer: Gateway session creation sees shared named providers. | config recovery/expansion + scope tests + real shared-provider chat | Native effective reader supports the library view |
| 0016 Independent gateway viewers | Forked connections share route identity while owning queues/session state separately. Consumer: Concurrent main/side discussion. | queue-close invariant + repeated concurrent PTY | Native independent gateway viewer API |
| 0017 Async transport conversion | Uses a client-declared async converter before generic SDK reconstruction. Consumer: Boltzmann auxiliary calls retain authorization/normalization. | real SDK async auth/account invariant + compression alias calls | Native custom-transport async conversion |
| 0018 Tool caller context | Context-local caller reaches registry handlers through direct/discovered/concurrent dispatch, then resets. Consumer: Saved specialist tool receives the real parent in gateway and CLI sessions. | caller isolation + actual CLI → specialist → file → exact report | Native plugin tools receive caller context in every dispatch path |
| 0019 Native refresh epoch reader | Exposes the existing read-only epoch query through the gateway store. Consumer: Native cache-safe operator refresh; default zero remains unchanged. | real read-only store A/B/A + native gateway-store regressions | Native facade includes the epoch reader |
| 0020 Desktop data ownership | Python GUI-data lookup honors the same existing explicit override as Electron. Consumer: Independent desktop/CLI cleanup plans target the owning profile's app data. No override preserves native defaults. | temporary foreign-app cleanup plan, profile A/B/A paths and read-only CLI maintenance checks | Native Python GUI helpers honor the Electron data-path override |
| 0021 Standalone MCP probe snapshot | Setup probes retain the supplied definition across native reconnect attempts. Normal live connections still reload their owner's saved configuration. Consumer: Replacing a profile's MCP key must not pass by retrying with its previous saved key. | Native probe/config-rebind/reconnect regressions and real loopback handshakes, rejected-key cancellation/recovery, A/B/A and explicit tool permissions | Native standalone probes cannot adopt a different saved credential or endpoint |
| 0022 Small-context budgeting | Admit 32K routes, fit auxiliary summary input, preserve the existing 64K trigger cadence and refuse oversized protected input. Consumer: SCI's smaller gateway models. Adapted from SCI commit `10dadf949e`. | Native agent/summary/profile tests, protected-input refusal and compression regressions | Native runtime safely supports these smaller main/helper windows |
| 0023 Route output budgets | Optional provider output-reservation method shared by startup, switch, fallback and preview; budget shrink preflights before the first request without defeating the post-summary latch. Consumer: gateways ignoring caller output caps. | Real native startup/switch A/B/A, shrink/latch invariants and native Gemini reservation regressions | Native route budgeting exposes and consistently consumes server-managed output limits |
| 0024 Context regression contracts | The below-minimum fixture derives from the admission floor; a shrinking destination preflights before provider evidence while preserving the post-summary latch. No production code or skipped tests. | Complete selected native compression lane on each pin | Upstream tests reflect the supported admission and shrink contracts |
| 0025 Scoped human-input timeout | Context-local deadline override consumed by the native clarification timeout resolver; no policy in core. Consumer: the bundled SCI clarification override, using the native plugin registration API. | A/B/A policy decisions, strict unlimited deadline ownership and native clarification regressions | Native human-input transports offer an equivalent scoped deadline |

| 0026 Reviewed skill staging | Optional unique quarantine and non-overwrite publication using existing native scanning/install bookkeeping. Consumer: SCI skill authoring and package-private skills. Adapted from SCI implementation. | Real scan/install collision and rollback tests, package hierarchy fixtures, native skill-hub regressions | Native public staging API provides equivalent per-review isolation and exclusive publication |


| 0027 Compact queue view | Optional collapsed native monitor and localized picker labels. Consumer: SCI F9/Alt+Q queue editor. | Actual prompt-toolkit picker interaction and preserved composer draft | Native supports the same presentation |
| 0028 Audio container MIME | Use actual returned audio bytes, not a provider filename extension. Consumer: browser read-aloud. | Real WAV/OGG/FLAC fixtures and A/B/A routes | Native audio router sniffs returned container |
| 0029 Title search ranking | Optional title ranking in the native page CTE before LIMIT, preserving workspace filters and late projection. Consumer: name-only sidebar search. | Old exact title beats newer partial matches, compression lineage and A/B/A | Native title search supplies equivalent ranking |
| 0030 Web conversation controls | Queue RPCs, reference-only side snapshots and cooperative per-chat controller handoff over existing native transports/leases. Keeps current canonical/transport/model guards. Consumer: SCI browser queue, side chat and Move chat here. | Durable edits, actual local control socket, foreign-profile refusal, retained writer on save failure and browser side chat | Native public APIs provide these operations |
| 0031 Editable web FIFO and handoff transport | Web messages retain individual envelopes; other native surfaces retain their merge contract. Handoff uses the pinned transport writer. | Independent edit/delete and original queue regressions | Native editable queue keeps individual user submissions |
| 0032 Provider reasoning capabilities | Forward exact support from provider extensions; do not narrow aggregator controls from advisory metadata. Consumer: model effort picker. | Provider hook, frontend picker, native model inventory | Native inventory exposes provider-declared levels |
| 0033 Conversation wire artifacts | Regenerated native TS/OpenRPC declarations for the preceding generic APIs, with explicit baseline variant. No runtime policy. | Native generated-contract check and frontend typecheck | Remove with the corresponding native APIs |

| 0034 Baseline title-ranking parameter | Add the reviewed optional argument to the older signature, which has no workspace filter argument. Baseline only. | Same before-LIMIT rank and A/B/A tests | Remove with baseline pin |

| 0035 Saved main-model effort | Persist an explicitly supplied main effort in the same native assignment save and return it in the auxiliary overview; display visibility remains separate. Consumer: SCI browser Models picker. | Real A/B/A native config and REST read projection; invalid values leave config unchanged | Native main assignment accepts and exposes effort |
| 0036 Queue regression transports | Use a writable transport fixture in native persistence/restart tests, now that queue updates are emitted during drain. No production changes or relaxed assertions. | Original durable-row, alternation and restart tests | Native fixtures provide real writer objects |
| 0037 Complete-response adapter wait | Honors the adapter's declared `completion_response_mode`, explicit operator timeouts and run budget; shows a truthful complete-response wait notice. Consumer: Boltzmann gateway JSON responses without stream events. | Real SDK/socket delayed-response + Stop tests, both native streaming/nonstream call paths | Equivalent native complete-response adapter capability |

| 0038 Themed standalone menus | Shared native curses palette reads the active profile skin, shades the full selected row and uses an arrow-key prompt-toolkit fallback when curses cannot initialize. Retains search, section headings, typed indices, back/cancel and gauge warnings. Consumer: all SCI setup/model/provider/plugin/tool menus. | A/B/A palette isolation, actual public-menu keyboard dispatch, native menu regressions and real PTY on both backends/pins | Native shared menus honor skins and offer equivalent keyboard fallback |
| 0039 Shared custom menu theme | Native composite plugin and session browsers reuse the shared menu palette, selected-row surface and escape-sequence decoder. Keeps provider configuration, search, session status colors and explicit deletion approval controllers. | Actual Linux PTY plugin/session screens and native browser/plugin regressions | Native custom browsers use the common theme |

| 0040 Authored terminal colors | Explicit painted backgrounds bypass stale host-theme caches per profile; paired terminal colors follow the painted surface. Reuses the RGB menu renderer on truecolor hosts, retains rich labels and full selection fills, and backports SCI truecolor REPL initialization. Consumer: exact SCI palette across CLI surfaces. | Actual RGB terminal captures, profile A/B/A, explicit limited-color overrides and native skin/light-mode/menu regressions | Native terminal rendering honors authored backgrounds and full RGB consistently |
| 0041 Response presentation hooks | Three generic wrapper methods customize response panels and stream opening/closing rules. Native defaults preserve Hermes formatting and leave turn handling, transformations, speech and billing actions in their existing controllers. Consumer: SCI horizontal response framing and separate usage footer. | A/B/A metadata/formatting tests, real PTY complete/streamed replies, native transform/stream/speech regressions | Native runtime provides equivalent response presentation hooks |
| 0042 Ordered usage output | Generic usage-print seam lets wrappers route token and account rows through one paint queue. Command-safe paints honor the active application's declared color depth. Native defaults retain plain stdout formatting. Consumer: SCI `/usage` ordering and exact account highlight colors. | Native session usage projection, A/B/A RPC snapshots, real PTY report ordering and RGB checks, native usage/render regressions | Native usage output offers equivalent ordered rendering and respects declared color depth |
| 0043 Transcript plain-output fallback | The wrapper print router preserves `_cprint`'s existing plain-stdout path when prompt-toolkit cannot import. No sink or unavailable renderer grants a side-view route. | Native missing-renderer fallback regression | Native wrapper routing preserves the documented stdout fallback |
| 0044 Cancellable MCP setup probes | Optional cancellation event around the existing native read-only probe, awaiting its task cleanup before returning. Default native calls remain unchanged. Adapted from original SCI. Consumer: profile/specialist MCP setup. | Real stdio profile creation A/B/A, native-loop cancellation cleanup and original native probe regressions | Native setup probes support equivalent owner-scoped cancellation |
| 0045 Startup canvas hook | Extract native startup's blank-line fill into one overridable method, retaining the upstream default. Consumer: SCI's clean terminal canvas before gateway startup. | Actual PTY startup, reply filtering, shell-mode restoration and inherited startup regressions | Native startup offers equivalent canvas preparation |
| 0046 Menu control-flow handoff | Transfer callback exceptions, including setup's `BaseException` navigation signals, through the menu application's result future to its synchronous owner. Keeps cancellation and back navigation out of the event-loop error prompt. | Real native menus: Escape/Back/Ctrl+C in profiles A/B/A; actual `/login` Escape in Linux PTYs on both pins | Native keyboard menus relay all control-flow exceptions to their owning wizard |
| 0047 Profile-owned credential guidance | When a provider owns profile-scoped credential resolution, suppress the generic environment-variable/config command and use the provider's own login guidance. Prevents users from bypassing authorization or writing secrets through the wrong setup path. | Real runtime resolution in a profile without a key while another profile has one; other providers retain generic key guidance | Native runtime distinguishes provider-owned sign-in from generic environment credentials |
| 0048 Empty resume notice | Let wrappers hide the notice for an empty saved conversation during startup or first use. Hermes keeps its default output. | Native quiet output and SCI resume with a real empty session | Native resume exposes equivalent notice control |
| 0049 Credential-independent model switch | Allow an open gateway session to switch away from a route that cannot authenticate. The gateway still resolves and confirms the target. Show provider-owned login guidance for profile-scoped credentials. | Real profile-scoped model selection before the first turn and native gateway model-switch tests | Native CLI can switch an open session without authenticating its previous route |
| 0050 Intentionally unconfigured sessions | Allow the gateway to restore a session whose profile explicitly has no inference route. Keep the session open for provider setup. | Real CLI startup, refusal to send before setup, and in-session selection of an authorized provider | Native session storage accepts an explicitly unconfigured route |
| 0051 Classic CLI handoff | Generic seams for reviewing a refused startup claim and moving to a validated resume target. Lease transfer rejects an occupied destination under the registry lock. Consumer: SCI terminal-to-terminal resume. | Real process handoff and profile-scoped lease tests | Native CLI provides an equivalent reviewed handoff |
| 0052 Classic startup menu | Optional curses-first single selection with compact keyboard highlighting and label entry in the text fallback. Consumer: SCI startup resume review. | Terminal navigation and cancellation on both runtime pins | Native picker can reproduce Perception Agent's startup confirmation |
| 0053 Startup session timeout | Gateway session stores can set a local wait budget for the initial create RPC. Consumer: SCI startup under disk contention. | One create request with the configured deadline | Native client supports a startup-specific create timeout |

| 0054 Connection-scoped plugin RPC | Exposes authenticated session/transport metadata to the handler and releases its in-memory resources on disconnect. Consumer: SCI terminal side chats. | Two-pin patch application, transport ownership, disconnect cleanup and PTY side lifecycle | Native plugin RPC provides equivalent scoped resources |
| 0055 Terminal rename command | Registers the SCI rename command for terminal help and completion. The SCI handler reuses the native title command. | Profile-scoped persistence and cancellation | Native runtime offers an equivalent terminal rename flow |

| 0056 Transient prompt logging | Omit user-text previews from normal turn-start logs when agent persistence is disabled. Consumer: temporary SCI side conversations. | Local inference PTY verifies that side user text is absent from turn logs | Native turn logging already honors transient history |

| 0057 Terminal queue default | Default busy Enter to the native FIFO. Explicit profile settings still select the preferred behavior. | Controlled terminal input during an active tool | Native default is queue |
| 0058 Transient steering logs | Follow the transient turn preview policy for steering text. | Controlled side steering log check | Native steer logging checks transient mode |
| 0059 Gateway queue adoption | Prepend and consume gateway turns using queue-aware operations. | CLI queue identity and terminal interaction checks | Native queue operations preserve local entry metadata |
| 0059 Saved conversation filter | Optionally omit empty launch records from history queries. Consumer: SCI terminal history and profile activation. | History tests preserve saved titles, pins and submitted input | Native history listing can skip empty launch records |
| 0060 Terminal queue management | Inline queue previews, cached admission identities, and an atomic queued-only delete operation. | Terminal picker edit and delete during an active tool | Native waiting-only removal and inline previews |

The baseline-only RPC implementation and executable example account for most patch volume. Other patches expose small generic seams. This is still a meaningful maintenance surface: every new Hermes pin must pass application and permission checks. It is not a promise that an arbitrary upstream release will merge without review.

The native desktop frontend is generated output. SCI presentation overlays and plugin contributions are recorded separately in `ui/native/.sci-branding.json`; they are not hidden core replacements. Generic APIs added here should be proposed upstream separately if the team chooses; no upstream contribution or publication is performed automatically.

| 0061 Inline clarification override | Inline agent execution preserves its live callback while honoring the active profile’s registered clarify handler. Consumer: SCI YOLO experiment decisions. | Real inline-executor A→B→A policy regression | Native inline clarification honors registered overrides |
| 0062 Startup gateway handshake | Use the startup budget while negotiating the gateway contract, before the one create request. | Delayed describe regression and live read-only probe | Native startup negotiation honors the create timeout |
| 0063 Ctrl+/ terminal alias | Normalize CSI-u and modifyOtherKeys Ctrl+/ to the legacy Ctrl+_ binding, including CSI-u lock modifiers. Consumer: SCI main/side switching. | Main and side selection using raw terminal key sequences | Native key parsing recognizes enhanced Ctrl+/ input |
| 0064 Terminal model switch boundary | Allow CLI wrappers to defer the common typed and picker model commit until the active turn settles. Consumer: SCI's terminal model selection. | Model selected during a controlled failed request, then used for the next request | Terminal choices take effect after the active turn |
| 0065 Terminal recovery interrupt hint | Show Ctrl+C on the Python CLI recovery notice, matching its existing stop control. | Controlled HTTP 502 and CLI interruption | Recovery hints describe the stop control for each surface |
| 0066 Provider setup decline | An explicit false result skips post-switch cleanup when the provider setup did not select a model. | Cancelled Boltzmann sign-in preserves the existing model and scope | Provider setup reports whether a route was saved |
| 0067 Model setup selection | Report successful model selections from direct config writers and preserve profile scope in the model-switch worker. | Model selection and cancellation across profiles A → B → A | Native model selection result and profile-scoped model switching |
| 0068 Switch before first turn regression | Update the native test fixture to exercise the credential-independent switch introduced in 0049. | First turn uses the selected model on the existing gateway session | Upstream test fixture supports credential-independent switching |
| 0069 Terminal status model | Let the distribution choose the footer's model name while sharing native alias formatting and cache counters. | SCI shows the selected model at idle even when usage still names the last turn's model | Footer model selection can be supplied by the terminal surface |
| 0070 Model revision conflict | Refresh the revision once for an explicitly refused model write when the session's route generation still matches. | A settling turn can advance the revision without losing the queued choice | Native model mutations handle a turn-settlement race |
| 0071 Dashboard listener options | Allow a distribution to brand its dashboard and bind the next free port while leaving the primary host record in place. | Dashboard starts with busy ports and an existing dashboard owner | Native standalone dashboard options cover branding and port selection |
| 0072 Terminal waiting queue | Use submission IDs to keep foreground prompts out of the queue view while the gateway claims them. The dock also excludes turns already adopted from the gateway. | An ordinary prompt shows no queue. A second prompt with identical text remains visible while waiting. | Terminal queue views distinguish waiting prompts from the active turn |
| 0073 CLI exit resume commands | Let a distribution provide copyable resume commands in the native exit summary. SCI supplies the managed launcher and owning profile. | Main and named profile resume commands resolve to the saved chat | Native exit summary accepts distribution launcher commands |
| 0074 NVIDIA Kimi K3.1 Pro | Add the exact model to NVIDIA NIM's fallback picker and declare native images, tools, context and reasoning in its provider profile. | Controlled OpenAI-compatible image request and SSE response | NVIDIA profile declares the same model capabilities and wire options |

Confirm that installed agsci includes patches 0064, 0069, and 0070, then verify that a queued model switch takes effect after the turn ends and the idle footer immediately shows the confirmed model.

`0075-code-output-artifact-provenance.patch` preserves explicitly declared
`files_modified` from a code cell's JSON output before stdout clipping. SCI verifies
those exact local files in the owning assignment before allowing a downstream handoff.
It does not scan a workspace for guessed outputs or grant arbitrary filesystem access.

`0076-linked-gateway-generation.patch` checks the SCI build generation at gateway attachment.
`0077-defer-linked-gateway-update.patch` allows the client to attach to a verified
compatible gateway while reporting a pending update. Fresh gateway processes use
the latest published generation when they start.

`0078-oauth-terminal-input-ownership.patch` lets SCI supply a cancellable OAuth
paste prompt. Browser approval or cancellation releases terminal input before
SCI opens the tool selection menu.

`0079-read-only-toolset-inventory.patch` lets the inventory use Hermes' platform
toolset resolver with already registered plugin metadata. The capability picker
can show effective toolsets without starting plugin discovery.

`0080-chat-completions-input-budget.patch` makes the assembled request's input
budget a hard limit for chat completions. The existing preflight compressor can
run before any over-budget request, including after a model switch or compaction.
If the request still cannot fit, preflight ends the turn before sending it.

`0081-files-tab-file-search.patch` resolves a Files-tab path that points at a
file to its directory with the file highlighted, instead of answering "Path is
not a directory", and adds a bounded filename search endpoint
(`/api/files/search`) that finds files and folders by name under the current
managed directory. Sensitive paths and symlinks are never followed or returned.

`0082-pm-windows-command-resolution.patch` resolves staged tool commands
against the staged environment's PATH on Windows: CreateProcess searches the
caller's PATH, so a provisioned `pnpm.exe` named bare was not found and the
web build failed before it started.

`0083-sci-command-branding.patch` brands the user-facing CLI help as Agent
Scientist: the parser identifies as `sci`, the header and the update command
describe Agent Scientist instead of Hermes Agent. Baseline uses the registered
variant (its parser differs slightly).

`0084-loopback-dashboard-owner-identity.patch` stamps the owner's OS subject
on the ungated loopback dashboard connection, so the dashboard can reopen the
owner's conversations that native Desktop or the terminal created. Baseline
uses the registered variant.

`0085-owner-may-open-unstamped-chats.patch` lets the machine owner reopen a
conversation that carries no login stamp. With 0084 alone the loopback
dashboard counted as the owner and was refused its own unstamped chats. Any
chat stamped for a different login stays refused.

`0086-owner-surface-in-ownership-verdict.patch` adds an optional
`owner_surface` to the chat ownership verdict, so the dashboard can say where
a chat is open ("This chat is open in the terminal"). It changes no decision.

`0087-remove-dashboard-audio-routes.patch` removes the dashboard's
`/api/audio/*` routes: microphone transcription, read-aloud synthesis and the
voice-conversation session are gone with the chat speech feature, and the
dashboard no longer ships its speech UI. The messaging gateway's own voice-note
synthesis is a separate path and keeps working. Baseline uses the registered
variant.

`0088-version-output-product-only.patch` keeps `--version` to the product and
version on the first line: no upstream hash carried on a distribution build,
and no install-method line. Baseline and candidate take the same patch.

`0089-specialist-dispatch-stays-visible.patch` keeps the `science_specialists`
plugin toolset out of the default deferral list, so the specialist-dispatch tool
is on the model's surface on every turn instead of hiding behind tool search.
Baseline and candidate take the same patch.

`0090-quiet-dashboard-startup-lines.patch` removes the internal
`→ Using web dist from HERMES_WEB_DIST: ...` startup line in `main_dashboard.py`
and suppresses the machine-parsed `HERMES_DASHBOARD_READY port=...` sentinel in
`web_server.py` when `dashboard` is attached to an interactive terminal
(`os.isatty(1)`), while keeping it intact for piped/logged spawns (Desktop, SSH,
and E2E tests) and headless `serve`. Baseline and candidate take the same patch.

`0091-cli-inline-image-chafa-sixel.patch` adds an optional `science_layer.chafa_images`
hook inside `hermes_cli/cli_inline_images.py` so Sixel/SSH terminals (where Hermes
otherwise falls back to half-blocks) or explicitly configured Chafa protocols render
crisp graphics through `_cprint(row, raw=raw)` while preserving Hermes's native
Kitty/iTerm2/half-block renderers as the fallback.

`0092-sci-distribution-update-check.patch` routes `source_check.check_for_updates()`
and `config.recommended_update_command()` for `sci-distribution` builds to
`science_layer.update_check` (`~/.sci/update-source.json` / `runtime/checkout.json`),
so CLI startup and `sci --version` show how many commits behind `main` the install is.

`0093-direct-toolset-sources.patch` gives the engine a general way to keep a plugin
toolset out of tool search per profile: `add_direct_toolset_source(callable)`. The
callable is asked on each classification, so one process that serves several profiles
answers for the profile it is serving. SCI registers one source that names the toolsets
enabled in saved specialists' private homes, which is where a package's plugin is
installed for its specialist. A specialist's own tools are therefore in its direct tool
list instead of behind the search bridge, where the default model spent its first turns
finding them and wrote a large call as text. No other agent in the profile has those
toolsets enabled. Before this only the specialist-dispatch tool was kept direct (0089).
An operator `tools.tool_search.defer` entry still wins. Same file on both pins.

`0094-sci-product-version.patch` exposes `product_version()` in
`hermes_cli/product_branding.py` (reading `distribution_version` from `.sci-build.json`)
and uses it in `format_banner_version_label()` inside `hermes_cli/banner.py` so the
Agent Scientist startup banner and `sci --version` report the Agent Scientist product
version (`0.2.0`) rather than the pinned upstream Hermes runtime version. Baseline and
candidate take the same patch.

`0095-sci-hermes-runtime-isolation.patch` isolates Agent Scientist runtime commands when
`SCI_COMMAND_NAME=sci` is set (and defaults `API_SERVER_PORT=8652` via `launch.py`), so
`relaunch.py`, `uninstall.py`, `doctor_platform.py`, `profiles.py`, `tools/environments/local.py`,
`main.py` (`_set_process_title`), and `main_dashboard.py` (`--status`) never execute,
overwrite, or remove a standalone Hermes Agent installation on the same machine. Baseline
and candidate take the same patch.

`0096-sci-cli-branding.patch` updates user-facing CLI help, epilogue examples, status/doctor/setup
headers, slash-command descriptions (`/version`, `/snapshot`, `/discard`, `/goal`, `/busy`), and
subcommand hints across `hermes_cli/` from `hermes` / `Hermes Agent` to `sci` / `Agent Scientist`,
while preserving internal module names, env vars, systemd unit names, and OAuth client IDs.
Baseline uses the registered variant.

`0097-sci-dashboard-product-version.patch` updates `_status_local_reads()` in
`hermes_cli/web_routers/status.py` so `GET /api/status` reports `product_version()`
(from `.sci-build.json`, e.g. `0.2.0`) as `version` instead of the pinned upstream
Hermes runtime version (`0.23.1`), while keeping `/api/system/stats`'s `hermes_version`
for `runtime_version`. Baseline and candidate take the same patch.

`0098-sci-doctor-branding.patch` replaces remaining user-facing `hermes` CLI command
hints (`hermes setup`, `hermes doctor`, `hermes config`, `hermes tools`, `hermes sessions`,
`hermes gateway`, `hermes skills`, `hermes memory`, `hermes plugins`, `hermes profile`,
and `restart Hermes`) across `doctor_config.py`, `doctor_tools.py`,
`doctor_connectivity.py`, and `doctor_state.py` with `sci` / `Agent Scientist` while
preserving `HERMES_*` env vars and wrapper detection regexes. Baseline and candidate
take the same patch.

`0101-dashboard-gateway-restart-detach.patch` updates `start_restart_replacement()` in
`hermes_cli/gateway_supervised_restart.py` so non-interactive callers
(`HERMES_NONINTERACTIVE=1`, such as the Web Dashboard) always detach the replacement
gateway instead of blocking in the foreground. Baseline and candidate take the same patch.

`0102-dashboard-gateway-start-and-cooldown.patch` adds a detached background fallback to
`_cmd_start()` in `hermes_cli/gateway.py` when invoked non-interactively
(`HERMES_NONINTERACTIVE=1`) without an installed OS service (matching `gateway restart`),
and updates `_spawn_gateway_restart()` in `hermes_cli/web_server.py` so a failed restart
(non-zero exit code) is not coalesced during the 10s cooldown window. Baseline and
candidate take the same patch.

`0103-sci-venv-runtime-python.patch` adds `preferred_runtime_python()` in
`hermes_cli/_launchers.py` and routes `runtime_command()`, `installation_command()`, and
`hermes_cli/gateway.py:get_python_path()` through it so externally managed venv installs
(such as SCI's locked science environment on Windows/macOS/Linux where `HERMES_RUNTIME_DIR`
holds PM tools but no PM venv is committed in `installs/<key>/facts.json`) keep
`sys.executable` instead of spawning bare PM store Python and failing with
`NoCommittedEnvironment` (`no dependency environment is committed for this install`).
Baseline and candidate take the same patch.

`0104-provider-model-cache-ttl.patch` lets a registered `ProviderProfile` declare a shorter
`model_cache_ttl` (seconds) that `cached_provider_model_ids()` in `hermes_cli/models.py`
honors via `min(ttl_seconds, int(profile.model_cache_ttl))`, so providers with rapidly
changing model catalogs (such as `boltzmann_models`, set to 180s) refresh automatically
without affecting other providers. Baseline and candidate take the same patch.
