# SCI colors and terminal surfaces

The reference is the existing SCI implementation. Its full default dark and
light color maps, prompt-toolkit style templates, terminal canvas/default-color
handling, and packaged shared frontend palette are retained. The six owned web
stylesheets already match SCI byte for byte, including opacity and gradients.

The CLI rendering fixes address actual differences rather than replacing those
color values:

- The main REPL now negotiates 24-bit color when `COLORTERM` advertises support,
  as SCI does. Previously its picker foreground/background were quantized even
  though the configured palette contained the correct hex values.
- Shared standalone menus choose their existing prompt-toolkit RGB renderer on
  truecolor terminals. Rich radio labels retain their status colors. The entire
  selected row receives the selected background. Curses and last-resort
  fallbacks remain available on other hosts.
- An explicitly painted skin background determines light/dark polarity before
  the cached host detection. A stale `COLORFGBG` or light-terminal preference
  cannot recolor an application-painted dark surface. This read is per profile.
- Paired terminal palettes and their authored background agree. Other skins
  retain native host detection when no background is declared.
- The extra opaque root style was removed. SCI's terminal-default canvas,
  elevated input surface, panels, borders, selected rows, bold text and italic
  hints now use the original style projection.

The shared default palette includes:

| Role | Color |
| --- | --- |
| Terminal canvas | `#080408` |
| Input surface | `#11080F` |
| Panel surface | `#260D1A` |
| Main text | `#FFE3ED` |
| Titles / selected picker text | `#FF7AA7` |
| Selected background | `#5E173C` |
| Rules | `#F52566` |
| Hints | `#C995AB` |

These values remain owned by `cli_layer/skin_defaults.py` and the packaged skin.
Custom profile skins remain authoritative; no profile/configuration file is
rewritten to enforce a theme. Rendering changes do not reload agent prompts,
credentials or conversation history. Source changes are synchronized into both
pinned builds; a fresh CLI viewer loads them.

## Opacity and device limits

The terminal style uses solid RGB plus text attributes. It has no independent
window-opacity setting. Window transparency/acrylic belongs to the terminal
application and cannot be made identical through these ANSI color values. No
terminal preference or operating-system setting is modified.

GUI CSS alpha values remain in the existing frontend styles. The native desktop
also contains newer Hermes visual features; they were not replaced with an older
stylesheet. This change targets the active terminal experience and preserves
those upstream features.

A terminal explicitly restricted to 8/16/256 colors still approximates the
palette. A truecolor host emits the authored RGB values. Font rendering, monitor
profiles and terminal window transparency remain properties of the display host.

## Verification

`test_scientific_color_surfaces.py` exercises real profile A → B → A color
resolution, stale light-host detection, paired palettes, actual ANSI RGB output,
REPL color-depth selection, explicit limited-color preferences, rich menu labels
and full-width selection backgrounds. The homes contain only controlled data.

The real terminal drivers inspect the rendered foreground, background and bold
attributes rather than merely comparing configuration files:

- `science_management_ui.py`: model picker, command palette and profile,
  specialist, skills, capabilities and catalog dialogs.
- `science_standalone_picker_ui.py`: truecolor, curses, missing-curses keyboard
  fallback, plus native plugin/session browsers.

The source audit and execution results are stored in the sibling workspace's
`evidence/exact-sci-colors/` directory. No production model requests or scientific
jobs are needed. Native Windows was not rerun during this color qualification.

Final qualification: each maintained pin passed 537 SCI tests (96 files),
165 native regressions (13 files), 78 real CLI dialogs and 73 exact RGB checks.
Both default advertised truecolor and explicit color-depth selection passed,
alongside curses, missing-curses fallback and custom-browser checks. Both
assemblies verify 704 owned files and their declared patch footprints.
