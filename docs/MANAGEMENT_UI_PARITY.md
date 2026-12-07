# SCI management commands in the Hermes distribution

The implementation reference is the current SCI checkout at
`/home/boltzmann20/storage2/Perception_agent`. Changes belong to this distribution;
the reference checkout and its `.sci` profiles, chats and credentials were not
copied or modified. Three parallel tasks covered inventory, native profiles and
saved specialists; their results were integrated and reviewed together.

## Commands and behavior

| Command | Implemented interaction |
| --- | --- |
| `/profile_list` | Same native profile registry, active marker, concise backend and capability summary. Themed picker activates the selected profile; Cancel leaves the session unchanged. No second profile database. |
| `/boltzmann_tools [domain]`, `/boltzmann_tools search <text>` | SCI domain → module → scientific-tool browser, search, domain aliases, pagination and details. The five transport helpers do not replace the scientific catalog. Availability and profile authorization remain separate from catalog visibility. |
| `/capabilities` | Searchable categories for tools, skills, MCP connections, plugins and service providers. Details distinguish saved selection, installed metadata, current-conversation visibility, missing setup and pending activation. Viewing does not probe or activate services. Missing standard MCPs can be configured only through explicit setup/permission review. |
| `/Create_profile [name]` | Name, skills, integrations, scientific modules, required credentials, optional sources, environment review and editable final review. Cancel retains existing profiles unchanged. After save, stay here or activate. |
| `/Update_profile [name]` | Destination picker when omitted; existing selections preselected. Shared selection/review flow, retained credentials unless replacement approved, atomic recoverable publication and concurrent-edit checks. |
| `/Create_subagent [name]` | Name, purpose or Markdown instructions, skills/modules, tools/packages, expected output and editable review. Native delegation remains the execution engine. |
| `/Update_subagent [name]`, `/subagent edit [name]` | Searchable destination picker when omitted; editing opens the saved specialist's review directly. No repeated initial questionnaire. |
| `/subagents [search]` | Searchable paginated browser with create, details, run, edit, copy, duplicate, import/export, status/history and reviewed disable/delete actions. |

Profile selection has independent Select all, Clear selection and Done controls
for skills, MCPs and plugins. Individual tools are reviewed where the connection
supports them. Specialist selection retains SCI's filtered-result controls, full
Boltzmann helper package and default permitted file/execution tools. Lists label
plugin-wide permissions honestly. Selecting items never grants missing service
credentials or overrides runtime restrictions.

Creation uses **main as the reviewed source**, even when launched from a named
profile, matching SCI. Updates combine main-available choices with the destination's
local choices. Approved service-key reuse means a private copy in the destination,
not a live link. Native shared LLM authentication is reused separately. Main's
execution backend is reviewed and reused with a profile workspace; custom mounts,
credential files and arbitrary environment forwarding are not inherited. A local
backend is profile separation, not OS-level filesystem isolation.

Optional profile sources retain independent reference-only, local-processing and
model-content access instructions. Setup never reads/uploads those contents. The
review additionally supports editing/removing individual source permissions. The
managed source section updates without replacing the user's custom persona.
Older restricted profiles keep their reviewed migration boundary.

Specialists retain Markdown instruction loading, multiple references, on-demand
large libraries, module selection, private capability setup and child-grant review.
References follow the existing explicit saved-content review; they do not silently
run source code. Saving a definition checks its revision before changing nested
execution settings. A conflict leaves the draft available. If a later settings write
fails, the UI reports the saved definition and remaining effective limits accurately.

All menus use SCI-styled native clarification dialogs. Closed action menus reject
unlisted choices; cancellation and timeout never authorize a pending action. Setup
from inside a specialist editor correctly propagates a request for a fresh viewer.
Unsaved specialist drafts survive only while that CLI/profile stays open. Choosing
a fresh conversation can discard them; the UI explains this before nested setup.

Saved changes apply to a new conversation. They do not rebuild the current cached
prompt, replace its tool schemas or silently grant revoked permissions. Navigation
runs after restoring the departing profile scope; saving another profile cannot
move its conversation writes into main.

## Files and architecture

All UI code is SCI-owned under `science/integrations/hermes/cli_layer/`:

- Inventory: `inventory_commands.py`, `inventory_metadata.py`,
  `inventory_capabilities.py`, `inventory_catalog.py`, `inventory_setup.py`.
- Profiles: `profile_wizard.py`, `environment_wizard.py`, `profile_credentials.py`.
- Specialists: `specialist_browser.py`, `specialist_commands.py`,
  `specialist_wizard.py`, `specialist_private_setup.py`.
- Shared interaction and dispatch: `wizards.py`, `cli.py`.

`science/boltzmann/profiles.py` and `profile_transactions.py` own reviewed profile
publication and persona recovery. `science/integrations/hermes/plugin.py` registers
aliases and marks interactive specialist creation terminal-only on remote surfaces.
Obsolete wizard implementations were removed rather than kept as a second flow.
No new Hermes-core patch was needed for this task.

## Verification

Both pinned runtimes receive the same owned source through
`python3 distribution/scripts/sync_edges.py candidate baseline`.

| Check | Result |
| --- | --- |
| Eight focused management test files | 31 passed, zero failures |
| Complete SCI suite, baseline Hermes v0.23.0 | 515 passed, zero failures; 88 files |
| Complete SCI suite, candidate Hermes v0.23.1 | 515 passed, zero failures; 88 files |
| Maintained source versus qualified source | Matching SHA-256 fingerprint on both full-suite reports |
| Actual Linux terminal management dialogs | 28 dialogs passed per pin, using native widgets and real keyboard input; zero model requests |
| Assembly ownership/source boundary | 697 SCI-owned files verified per pin; no new native patch |

Behavior tests cover source/main scope, A → B → A state separation, cancellation,
credential validation decisions, source/persona interruption recovery, concurrent
updates, read-only inventory, explicit MCP setup, specialist review/save ordering
and nested setup exit propagation. Tests use fresh temporary homes and controlled
service responses; no scientific jobs were submitted and no existing credentials
were imported. Canonical `distribution/scripts/test.py` invokes each pinned
runtime's `scripts/run_tests.sh` with clean test environments.

Evidence is retained outside the source tree under
`../evidence/management-ui-parity/REPORT.json`, with the complete logs and terminal
records alongside it. These checks do not qualify every Windows/macOS
terminal, live provider or backend. No commit, push or live-state migration was
performed.

## Load the changes

An already-running viewer retains its loaded implementation. When idle, exit and
restart the same independent state set:

```bash
cd /home/boltzmann20/storage2/sci-hermes-prototype/distribution
./bin/sci-prototype --state-set parity-review --cli
```

Existing login and saved history in that new installation remain available.

## Exact Boltzmann catalog picker follow-up

`/boltzmann_tools` now uses the original SCI catalog flow and SCI question-card
renderer, rather than the pinned Hermes question renderer. It retains the radio
markers, spacing, hint, bounded scrolling, wrapping and long-title clipping.
The default palette/style definitions match SCI; custom profile skins remain
respected. The product name continues to come from the active skin.

Catalog resolution now follows native metadata-only installed-plugin discovery,
including profile-local precedence and the older module-registry fallback. The
legacy-isolation notice and `/boltzmann_login` guidance match SCI. The additional
prototype `--page` UI parser was removed; pagination uses SCI’s Next/Previous
controls. Catalog visibility does not grant tool execution permission.

The original renderer and viewport live in `question_panel.py` and
`picker_viewport.py`; `picker_panel.py` retains SCI’s title geometry.
`pickers.py` adapts missing native form fields and keyboard boundaries for all
SCI dialogs, with shared overlay rendering in `picker_panels.py`. Escape returns an unanswered cancellation;
arrows, number shortcuts and Enter cannot select a hidden Other option.
Native selection and permission controllers retain their existing behavior.

The focused behavioral tests cover per-profile canonical/legacy catalogs,
metadata-only discovery, A → B → A scope, 24/42-row scrolling, active-skin styles,
closed-menu selection and Escape cancellation. Current qualification and actual
terminal captures are recorded in `../evidence/catalog-picker-parity/REPORT.json`.
The earlier management counts above describe the preceding implementation pass.

Final follow-up qualification: 517 tests passed in 89 files on each pin, with zero
failures; 49 actual Linux terminal dialogs and 21 captured catalog radio-card
frames per pin. Seventeen source-body/style comparisons match SCI after import
namespace adaptation. Both assemblies verify 701 owned files. No native patch,
production model request, scientific job, commit or push was introduced.

## Capabilities viewer follow-up

`/capabilities`, direct search and explicitly requested default setup now use the
same SCI question-card viewer as `/boltzmann_tools`. The shared viewer now also serves other CLI dialogs; see
[Shared pickers](SHARED_PICKERS.md). Category selection, eight-entry pages,
search, details, Back/Done and the empty-result flow retain SCI's original browser
functions. Escape cancels without an answer. Unnumbered capability cards ignore
numeric shortcuts, including hidden Other shortcuts.

Inventory retains SCI's installed/configured, enabled, live-conversation,
missing-setup and pending-next-conversation distinctions. Plugin details now show
missing credential-slot **names**, never secret values. Disabled-skill matching
recognizes the relative path, folder name and frontmatter name. Deferred tool names
are not reported as live schema entries merely because discovery can find them.
Interactive input dialogs remain visible without rewriting saved exclusions.

Runtime adaptation stays read-only: native profile/config/secret readers and the
already loaded registry supply the metadata. The selection reader avoids the
plugin-activating configuration UI resolver. Native aliases and live remote schema
names remain visible. Merely opening the view does not install, probe, authorize,
refresh schemas or rebuild a conversation prompt.

“Set up connection” opens setup for the selected MCP. “Set up missing defaults”
opens batch selection from the capabilities list. Both use the established
connection approval, handshake and individual-tool allowlist review.
Disabled/custom existing connections and exclusions remain intact; failures offer
retry/removal. Reviewed connections are saved atomically only after confirmation,
with concurrent-edit protection and next-conversation activation. Approved managed
downloads may remain after cancellation; no current conversation tools are changed.

The current evidence is indexed under
`../evidence/capability-viewer-parity/REPORT.json`. Tests use new temporary homes,
synthetic credentials and controlled handshake results. The actual terminal
journey covers all five categories, pagination, details, searches, Escape and
cancelled setup; service setup is tested with controlled responses rather than
production calls. Existing profiles and credentials are not copied. Nothing is
committed or pushed as part of this pass.

Final capabilities verification: 521 tests passed in 90 files on each pinned
Hermes version, with zero failures. Each Linux terminal journey passed 78 dialogs
and captured 32 capability radio-card screens. Ten focused checks cover browsing,
profile metadata and controlled setup outcomes. Both assemblies verify 701 owned
files; no additional native patch was needed.


The later Boltzmann execution/dock qualification is recorded in
[BOLTZMANN_EXECUTION_PARITY.md](BOLTZMANN_EXECUTION_PARITY.md). Earlier test/dialog
counts in this report remain historical to their individual implementation passes.
