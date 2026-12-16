# Template reference

Import: `#import "@local/specdeck-report:0.1.0": *` (the build script supplies the package).

## `report` (apply with `#show: report.with(...)`)

| Argument | Meaning |
| --- | --- |
| `kicker` | short teal line above the title (subject: compounds, sample, topic) |
| `title` | report title |
| `byline`, `date` | author line and date under the title |
| `credit` | footer line on every page (data source, report ID, revision) |
| `lead`, `lead-caption` | figure across the page under the title, and its caption |
| `kind` | label in the running header (default "Narrative report") |
| `theme` | partial theme merged over the default (below) |

## Content helpers

| Call | Result |
| --- | --- |
| `= Heading`, `== Subheading` | numbered sections |
| `#figure(natural(image("figs/x.svg")), caption: [...]) <fig:x>` | column figure, floated; cite as `@fig:x` |
| `#wide-figure(natural(image(...)), caption: [...], label: <fig:x>)` | full-width figure at the top of a page |
| `natural(image(...))` | the figure at its own size, never scaled or cropped; use it for every figure file |
| `#datatable(columns: n, header: (...), ..cells, note: [...], caption: [...]) <tab:x>` | numbered table, journal rules, note below; without `caption`, a plain table |
| `#claim[...]` | bold lead of a caption |
| `#cpd[2]` | compound number in text |
| `#keyphrase[...]` | teal emphasis for one key phrase |
| `#tablenote[...]` | small grey note (used by `datatable`) |
| `- item` | list with teal diamond markers |
| `*bold*`, `_italic_`, `#sub[..]`, `#super[..]` | inline formatting |

`datatable` columns: an integer (all sized to content, spare width spread between them) or a Typst column list
such as `(auto, 1fr, auto)`. A `1fr` column takes all the spare width and can squeeze the others in one column; prefer
an integer there.

## Theme keys (for `theme:` overrides)

`fonts` (serif, sans) · `colours` (accent, ink, caption, meta, foot, hair) · `page` (paper, margin, columns, gutter)
· `header` (brand, kind, sizes) · `body` (size, baseline, paragraph-gap) · `kicker` · `title` · `byline` · `heading`
· `list` · `figure` (supplement) · `caption` · `table` · `note`. Values are in `theme.typ`; override only what you
need, e.g. `theme: (page: (columns: 1))`.

## Typst pitfalls

- These characters are markup in text: `* _ # $ @ < > ~ \` and backticks. Write a literal one with a backslash:
  `\#`, `\$`, `\*`, `\_`, `\@`, `\<`, `\~`. A bare `~` is a non-breaking space, so "~0.2 mol%" silently loses
  its tilde; write `≈` or `\~`.
- Keep short units together: `#box[_m/z_]` stops "m/z" breaking at the slash.
- Panels: refer to them as "@fig:ms c" (prints "Fig. 3 c").
- `_..._` italic only works at word boundaries: write `¹#emph[J]#sub[CH]`, not `¹_J_CH`.
- Sub- and superscripts: Unicode (CDCl₃, ¹H, cm⁻¹, [M+H]⁺) or `#sub[..]` / `#super[..]`.
- Long unbroken strings (SMILES, hashes, paths, long chemical names) do not wrap; put `\u{200b}` (zero-width space) after `(`, `)`,
  `=` or `/` to allow breaks, or set them as `#raw("...")` in a table.
- A label (`<fig:x>`) goes right after the figure call, on the same line or the next, with no blank line between.
- Dashes: `--` gives an en dash (–) and `---` an em dash (—); quotes are made typographic automatically.
