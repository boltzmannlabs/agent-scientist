# SCI distribution migration status

The replacement is assembled independently under `/home/boltzmann20/storage2/sci-hermes-prototype`. The original SCI checkout is a read-only extraction source. Installed `sci`, existing `.sci`/`.hermes`, credentials, histories, remotes and production processes are not migration targets.

## Implemented ownership

- Official Hermes source stays external and pinned. The baseline is v0.23.0 and the selected candidate is v0.23.1. Assembled runtimes are disposable build output.
- `science/` owns Boltzmann login, contracts, validation, scientific catalog, bounded upload receipts, provider/model adapters, gateway-account display, profile capability selection and named specialists.
- The native gateway, conversation database, agent loop, compressor, tool dispatcher, delegation engine and execution backends remain Hermes implementations.
- SCI's CLI extension owns profile activation, complete human resume, side view, progress display, authoring commands and human-only Markdown export. It uses native sessions and scoped viewer connections.
- Shared LLM availability and external Codex file references are optional inference policy extensions. Research-service credentials remain profile-specific. Definitions, grants and prompt/tool snapshots are not rebuilt in an existing conversation.
- The complete SCI browser renderer is preserved. Both pinned native desktop workspaces are generated separately, with SCI assets, Boltzmann onboarding and scientific navigation. The older release uses its pinned npm lock; the candidate uses pnpm.
- All 91 source skill names are represented. Same-name shared skills come from current Hermes; source-only instructions/resources are additive SCI overlays. Existing user choices are not overwritten.
- Twenty-one registered generic compatibility patches are maintained: nineteen on candidate, plus two older-pin official RPC backports on baseline. Scientific conditional logic stays outside the Hermes core.

## Real application evidence

Controlled local transports exercise native CLI chat with all four Boltzmann aliases, cross-provider switching and `/usage`; shared custom-provider and rotating Codex A → B → A requests; named specialist delegation through tool discovery, child file execution and exact report delivery; browser chat and profile creation; and Electron chat/reload/scientific navigation on both pins.

The terminal journey exercises concurrent main/side conversations, buffering of parent completion, profile round trips and saved side context. Larger scrollback qualification is tracked separately rather than inferred from short-chat success.

Final frozen-source gates pass on both pins: 373 SCI compatibility cases and 525 selected native regression cases each. Fresh archive assembly matches 23,219 baseline and 24,250 candidate source files.

Both pinned CLIs also pass actual masked cancellation, main/side clarification, mouse drag-copy, Ctrl+C selection copy, multiline paste and exact image transfer. The audit corrected side-modal output ownership, the renderer's mouse filter, and missing image forwarding. Native specialist stop/steer ownership checks pass after these changes.

Both actual terminal profile wizards now pass creation/update cancellation, Select all/Clear selection/individual selection, saved source references, activation, shared LLM access and history restoration. Explicit copied and masked new Boltzmann keys are checked against the loopback authentication service. The audit fixed an overflowing catalog panel, disabled-service preselection, invalid-target errors, native skipped-answer handling and activation of a profile literally named `main`. No additional core patch was needed.

The later recovery audit extends that journey to eleven checks and nine loopback authentication responses per pin, including rejected keys and explicit retry/another-key/removal/cancellation. It verifies the full scientific persona in actual model requests and preserves existing personas on editing. Fast numeric selection also exposed a real native database-initialization race. Activation now waits briefly using one read-only connection; persistent failures keep the current profile without repairing or discarding history. These changes remain in SCI's adapters rather than new Hermes patches.

Native skill-default editing and MCP setup now have an additional audit. Effective global/CLI skill exclusions are preserved on unchanged edits, while an explicit selection clears only that CLI restriction. Real native MCP handshakes against a loopback service verify rejected-key cancellation, removal and correction, repeated empty-tool selection, exact current-tool grants and A→B→A isolation. The native probe had incorrectly retried using an old saved key; patch 0021 fixes that generic setup behavior without disabling live connection refresh. No research tools run during discovery.

Existing destination plugin settings and credentials now survive profile editing. New approved loaded user plugins reuse their installed code and actual native toolsets, with credentials scoped independently; CLI and browser paths are covered. Docker profile creation now checks metadata/pins the cached image, prevents automatic host-directory inheritance and offers approved missing-image download inside the CLI flow. Real native Docker execution across A→B→A passes on both pins and removes only its own test containers. Offline failed-download/dependency fixtures and actual terminal Ctrl+C cancellation cover recovery without a published profile or changed key.

The source installer now provisions the independent CLI/web/desktop stages with stop-on-failure journals. A separate Linux workspace began without builds, environments or private state, completed CLI/web installation after correcting two cold-start defects, and passed actual CLI/browser chat and scientific profile creation. Failure/retry evidence remains intact. Rejected replacement login is reported as failure without replacing a working saved key.

Use [the current report](REPORT.md) for final run IDs/counts and [the feature ledger](FEATURE_PARITY.md) for boundaries. Earlier failed or source-invalidated runs are retained in evidence; they do not qualify later code.

## Remaining release work

Normal sandboxed Electron launch is blocked by this Linux host's sandbox configuration. The test display's explicit override is not a production launch method. Signed Windows/macOS installers and remote execution targets have not been qualified. Private service acceptance requires approved credentials and test inputs; no production scientific jobs or credit deductions were used here.

Legacy-state migration is copy-only and opt-in. No live migration, commit, push, publication or production updater activation has occurred.

The extended audit now covers 57 controlled requests and three profile round trips per pin, with exact cached request prefixes and duplicate-free native history. All 21 registered SCI browser pages render after readiness. The manual uses `/manual`; the SCI API boundary adapts native home/version fields and disables in-place updates of assembled output. The managed update status explicitly reports the absent prototype release feed. These fixes remain entirely in the SCI layer and add no core patch.

The subsequent paired specialist audit runs twelve named specialists per pin across two profiles, with two concurrent children at a time, buffered hidden completions, owned steering/stop and eleven exact completed reports saved once in native history. Standalone quick setup also receives a real terminal audit: clean menu/secret cancellation, failed-key exit status, retained verified login on model cancellation, successful model selection and subsequent chat. The audit fixed unhandled secret-prompt interruption and misleading setup completion output in SCI's own setup/entry adapters; no Hermes patch or delegation policy was added.

The public standalone Boltzmann login entry now shares clean cancellation and failure status behavior. Five additional actual CLI cases preserve a working key and unrelated credentials. SCI also hides retired `/history` from its help/palette/completion using Hermes's existing visibility hook, with `/resume` retained and the base native registry untouched. Current CLI help and native suggestion/palette checks cover that distinction. These changes remain in the SCI layer.
