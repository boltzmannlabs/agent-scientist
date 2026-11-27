# SCI presentation in the Hermes distribution

This phase aligns the new distribution with the current SCI source at
`/home/boltzmann20/storage2/Perception_agent`. It imports implementation and
packaged visual resources only. No old profiles, messages, credentials, or `.sci`
configuration were copied. Existing running viewers were not stopped.

Activity/composer alignment now also follows SCI's classic layout, with thinking
above the input and the status bar below it. See
[SCI activity layout](SCI_ACTIVITY_LAYOUT.md) for implementation and current
qualification commands; the historical counts below describe the earlier phase.

## Implemented

| Surface | Result |
| --- | --- |
| CLI startup | SCI science lettering/linework, Boltzmann welcome card, original profile/model/workspace/capability table and responsive layout. |
| Welcome animation | Original rotating Boltzmann frames, the same sizing limits, stop on first key, and one still card retained when dismissed. Animation frames never become chat messages. |
| Terminal background | SCI background `#080408`, rose foreground, elevated composer and modal surfaces. Default terminal colours are restored on exit and reapplied by a fresh viewer. `NO_COLOR`, dumb/noninteractive terminals and explicit colour-depth preferences remain respected. |
| Theme | The original dark and light palette data and authored CLI base styles are packaged. The CLI’s legacy `default` choice resolves to SCI neon when there is no authored `skins/default.yaml`. Existing custom skins are retained. |
| Pickers and overlays | Shared SCI renderer, palette, radio/checkbox markers, wrapping and scrolling for model selection, command palette, secrets, approvals, clarification, queue, resume, profiles and specialists; standalone setup/provider/tool menus use the same skin. Changing presentation does not replace native permission or model-selection logic. |
| Status bar | SCI profile label at the left (`main` for the default profile), side status, separators, adaptive context meter, title badge and narrow-width clipping. |
| `/new` | Reviews the request, preserves the departing chat and requests one fresh viewer through the existing launcher. Configuration/tools/code load in the new viewer. Queued or running work blocks switching; an already submitted remote job is not resubmitted. |
| Browser | All compared browser CSS and public visual resources already match SCI; these were retained. Browser API adapters continue to target the pinned Hermes runtime. |
| Desktop | Current SCI marks/placeholders, icons, wordmark and SCI theme labels are packaged by the branding assembly. The application remains isolated under the prototype app ID and data directory. |

`/new` uses a fresh process in the same terminal, as the SCI refresh flow does. It
does not create an additional operating-system terminal window. The new startup
clears the visible terminal screen and displays the SCI welcome again; saved chats
remain available through `/resume`.

## Ownership and files

SCI presentation lives under `science/integrations/hermes/cli_layer/`:

- `presentation.py` joins existing CLI lifecycle hooks to the SCI views.
- `banner_science.py`, `banner_art.py`, `terminal_tables.py`, `welcome_animation.py`
  and `logo_animation.py` provide the original artwork and welcome presentation.
- `terminal_appearance.py`, `skin_defaults.py`, `theme.py`, `status_bar.py`,
  `cli_context_meter.py` and `data/` own colours, layout and visual resources.
- `cli.py`, `side_surface.py`, `cli_queue_picker.py` and `profile_label.py` connect
  these views to the existing main/side surfaces.

`distribution/branding/` owns portable theme and desktop resources.
`distribution/scripts/desktop_branding.py` applies them to disposable native
workspaces. `launch.py` preserves the supported terminal colour preferences.
No new native patch was required for this presentation phase. Hermes remains the
session, authorization and execution owner; a cosmetic redraw never rebuilds an
existing conversation’s model prompt.

## Verification

Evidence is retained outside source control in `../evidence/presentation-parity/`.
The current resource audit checks:

- Identical dark and light palette dictionaries and original CLI base styles.
- 36 identical visual resources: 18 browser CSS/public resources, 15 desktop image
  resources plus the original desktop mark component, and two CLI artwork files.
- Equivalent welcome, animation, table and terminal-colour renderers after adapting
  their import/resource namespace.
- Six rendered welcome previews at 40, 80 and 120 columns, in normal and compact
  density. These are render previews, not operating-system screenshots.

The focused regression suite uses real prompt-toolkit application construction,
real native session stores and A → B → A temporary homes. It covers palette scope,
terminal colour restoration, cancellation, saved-context preservation and one
native-owned exit during a fresh-viewer transition. Real terminal journeys verify
startup, two `/new` restarts, resume search/selection, masked Boltzmann login,
account rendering and continued chat using controlled loopback responses.

| Final check | Result |
| --- | --- |
| Complete SCI suite, baseline v0.23.0 | 502 passed; zero failures |
| Complete SCI suite, candidate v0.23.1 | 502 passed; zero failures |
| Desktop type check, tests and build | Passed on both pins; 20 frontend tests each |
| Actual Linux CLI | Both pins passed; three controlled model requests each |
| Actual Windows 11 ConPTY | Completed seven-request presentation journey passed, including profile switching, side views, `/new`, resume and background completion; final legacy-default-alias recheck was blocked when SSH became unreachable |
| Resource audit | 36 matching resources, matching palettes/base styles, five equivalent presentation renderers |
| Assembly boundaries | 690 SCI edge files verified per pin; no additional native patch |

Both full suites qualify the same maintained-source fingerprint. Source hashes,
full logs and terminal records are indexed in the evidence report.
Desktop checks/builds use the packaged branding on both pinned frontends. Windows
qualification uses the separate Windows 11 laboratory installation, new profiles
and loopback inference. No production scientific job or production model request
is part of these tests. The last additional Windows run could not be observed to
completion after the host lost SSH connectivity; no passing result is claimed for
that run. The retained earlier seven-request journey is identified separately.

Terminal fonts, glyph coverage, colour support and DPI belong to the terminal
host. The desktop retains the pinned upstream GUI framework and its newer native
layouts; this work aligns SCI presentation and assets, not every historical GUI
pixel. Signed native installer release qualification and macOS execution are
separate from these source/build checks. The full functional-parity audit remains
a separate phase.

## Load the updated presentation

When your current CLI is idle, exit normally and restart the same state set:

```bash
cd /home/boltzmann20/storage2/sci-hermes-prototype/distribution
./bin/sci-prototype --state-set parity-review --cli
```

Your existing new-installation login and saved conversations remain available.
No commit or push was performed for this task.

The global picker implementation and current verification are documented in
[Shared pickers](SHARED_PICKERS.md).
