# Shared SCI terminal pickers

All CLI selection dialogs use the SCI presentation layer. The inventory-only
rendering switch has been removed. New commands using the existing native picker
methods inherit the same presentation automatically.

| Surface | Shared implementation |
| --- | --- |
| Profile creation/update, specialists, skills, tools, capabilities, scientific catalog, clarification and resume dialogs | `cli_layer/pickers.py`, `question_panel.py`, `picker_viewport.py` |
| Provider/model/effort selection and Ctrl+P command search | `cli_layer/picker_panels.py`, using the same panel geometry and viewport |
| Confirmation, command approval, credential, connection and sudo prompts | `cli_layer/picker_panels.py`; native modal controllers still own the decisions |
| Standalone quick setup, model/login, tools and plugin configuration menus | Native shared menu functions, themed through compatibility patch 0038 |
| Custom native plugin manager and standalone session browser | Reuse the same native palette and key decoder through patch 0039 |

`cli_layer/` means `science/integrations/hermes/cli_layer/`. Product presentation
lives there, not in the upstream runtime. Assembly applies the two generic native
menu patches to both pinned runtimes. They contain skin/key/fallback support, with
no Boltzmann-specific conditions.

The shared presentation uses SCI's radio/check markers, selected-row surface,
rounded cards, inline titles, spacing, wrapping and bounded scrolling. Colors
come from the active profile's skin through the existing `theme.py` and
`skin_defaults.py`. Standalone menus honor the same skin roles, including the
entire selected row. Gauge warnings and session outcome colors remain semantic.

Fixed-choice questions enforce their declared `allow_other` and
`numbered_choices` settings everywhere, not only in the scientific inventory.
Escape returns cancellation; it does not approve a default. Multi-select,
free-text, filtering, paging, provider/model mapping and permission checks retain
the native controllers. Newer Hermes account-allowance annotations are retained.
Secret values never enter the display fragments.

Standalone commands and `/login` use the same SCI entry point as chat. It loads
the owning profile skin once, maps the legacy built-in `default` choice to SCI
neon in memory, and preserves any authored `skins/default.yaml`. Opening a menu
does not rewrite configuration or silently switch the selected model.

When curses cannot initialize on an interactive terminal, the shared standalone
menus use the SCI arrow-key prompt-toolkit fallback. Search, multi-selection,
non-selectable headings, back/cancel and original result indices are preserved.
Non-interactive cancellation and last-resort numbered fallbacks remain native.
The two specialized browsers retain their native fallback behavior without curses.

A real-terminal test caught another custom-browser problem: CSI arrow sequences
could be mistaken for Escape. Those browsers now reuse the native escape-sequence
decoder while preserving printable search input and explicit deletion approval.

## Verification

Use `distribution/scripts/test.py` to invoke the native canonical test runner.
Focused tests include shared overlays, 48/100-column layouts, 24/42-row scrolling,
profile A → B → A, closed-choice boundaries, hidden secrets and unchanged cached
prompt/tool state. Standalone fallback tests drive real prompt-toolkit key input.

`evals/compatibility/science_management_ui.py` drives actual CLI commands in fresh
profiles, including model selection, Ctrl+P, profile creation/update, specialist
creation/update and both scientific viewers. Each maintained pin completes 78
dialogs with 73 captured shared-picker frames, with no model/scientific requests.

`evals/compatibility/science_standalone_picker_ui.py` exercises both shared menu
backends and the two custom browsers through a real Linux PTY. It checks keyboard
selection, heading skipping, checklists, search and cancellation. The fallback is
exercised on Linux with curses deliberately unavailable; this is not a claim of
fresh native Windows testing.

Qualification results and captures are under the workspace's `evidence/`
directory. The whole-tree change manifest includes prior uncommitted work and
must not be treated as a task-only commit list.

## Loading the change

Both disposable assemblies are synchronized. Open a fresh `sci-prototype --cli`
viewer, or use `/new`, to load the updated CLI class. Authentication, saved
profiles, chat history and the model's cached prompt are not migrated by this UI
change. A gateway restart is not required.

Final qualification: 535 SCI tests in 95 files and 127 native menu regression
tests passed on each pin, with zero failures. The native key-reading API remains
unchanged. Both assemblies verify the owned sources and declared patch series.

## Exact SCI color rendering

The CLI now emits the original SCI RGB values on truecolor terminals rather
than quantizing them to 256 colors. Shared menus use the RGB renderer when
supported; curses and limited-color fallbacks remain available. Explicit
prompt-toolkit color-depth preferences remain honored. The terminal canvas
inherits SCI defaults instead of adding an opaque full-screen style.

See [SCI color parity](SCI_COLOR_PARITY.md) for the source comparisons, actual
terminal color checks, and the terminal-window opacity boundary.
