# specdeck-report (Typst template)

The SpecDeck report style as a versioned Typst package. Reports hold content only; every visual decision lives in
`theme.typ`.

## Files

| File | Holds |
| --- | --- |
| `typst.toml` | package name and version (the single source of the version) |
| `theme.typ` | **all style values**: fonts, colours, page geometry, sizes, spacing; `merge` and the theme state |
| `lib.typ` | public API: `report()` applies the theme to the document; re-exports the helpers below |
| `page.typ` | running header and footer |
| `title.typ` | title block: kicker, title, byline, lead figure, rule |
| `blocks.typ` | content helpers: `claim`, `keyphrase`, `cpd`, `tablenote`, `natural`, `wide-figure`, `datatable` |
| `marks.typ` | small graphic marks (diamond, separator bar) |

Components take every value from the theme; none hard-codes a size or colour.

## Writing a report

```typst
#import "@local/specdeck-report:0.1.0": *
#show: report.with(
  kicker: [Compounds · topic], title: [A claim as the title],
  byline: [Written by Claude (Opus 5.5) with SpecDeck], date: [28 October 2026],
  credit: [SpecDeck report 7c4f9a5f · revision 10a1dca2],
  lead: image("figs/scheme.svg"), lead-caption: [#claim[What it shows.] Detail.],
)

Opening paragraph with one #keyphrase[key phrase]; compound #cpd[2].

= Section
Text citing @fig:ir and @tab:h1.

#figure(image("figs/ir.svg"), caption: [#claim[Claim.] Detail.]) <fig:ir>
#wide-figure(image("figs/h1.svg"), caption: [#claim[Claim.] Detail.], label: <fig:h1>)
#datatable(columns: 3, header: ([δ#sub[H]], [Mult.], [Assignment]),
  [1.85], [s], [CH₃ A],
  note: [Footnote.], caption: [#claim[Assignment.] Conditions.]) <tab:h1>
```

Figures are SVG from SpecDeck with their text in Inter. `figure` floats within a column; `wide-figure` spans both.

## Changing the style

- **Restyle everything:** edit values in `theme.typ`, rebuild the reference report and inspect the changed pages
  (`build.py tests/benzoin/report_benzoin.typ --check`), then accept with `--update-reference`.
- **A variant** (single column, another accent, a compact SI style): pass a partial theme; it merges over the default.
  `#show: report.with(theme: (page: (columns: 1), colours: (accent: rgb("#002147"))), ...)`
- **Change one component** (say the header): edit only its file; it reads its values from `t.header`.
- **New style value:** add it to `theme.typ` first, then read it in the component. Never put a literal in a component.

## Versioning

Bump `version` in `typst.toml` (and the folder name) when the look changes. The version is written into each PDF's
metadata (keywords: "SpecDeck report template X.Y.Z"), so any PDF says which template built it.
