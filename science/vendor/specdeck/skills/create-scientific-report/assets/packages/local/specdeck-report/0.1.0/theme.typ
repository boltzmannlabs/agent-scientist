// Every visual decision of the SpecDeck report lives in this file. Components read these values; they hold none
// of their own. Change a value here, rebuild, and every report follows.
//
// Text styles give `size` and `baseline` (baseline-to-baseline distance, as in TeX's \fontsize{size}{baseline}).
// A report or a variant overrides any subset: #show: report.with(theme: (page: (columns: 1)), ...)

#let default-theme = (
  fonts: (serif: "Source Serif 4", sans: "Inter"),
  colours: (
    accent: rgb("#0F766E"),   // SpecDeck teal: brand mark, numbers, kicker, key phrase, list markers
    ink: rgb("#141414"),      // body text
    caption: rgb("#4A4A4A"),  // caption text
    meta: rgb("#6A6A6A"),     // byline date, header label, table notes
    foot: rgb("#8A8A8A"),     // footer credit
    hair: rgb("#BDBDBD"),     // rules and separators
  ),
  page: (
    paper: "a4",
    margin: (left: 32pt, right: 32pt, top: 66pt, bottom: 48pt),
    columns: 2,
    gutter: 18pt,
    header-gap: 11pt,         // header rule to text
    footer-gap: 17.4pt,       // text to footer baseline
  ),
  header: (brand: "SpecDeck", kind: "Narrative report", brand-size: 11pt, brand-weight: 700, brand-tracking: -0.165pt,
    mark-size: 7.5pt, mark-gap: 3.5pt, label-size: 6.8pt, label-weight: 500, label-tracking: 0.54pt, label-gap: 8pt,
    rule: 0.4pt, rule-gap: 3pt),
  footer: (size: 6.6pt),
  body: (size: 8.9pt, baseline: 11.9pt, numbers: "old-style", justify: true, paragraph-gap: 5pt,
    strong-weight: 600, lang: "en", region: "gb"),
  kicker: (size: 7.2pt, baseline: 9pt, weight: 800, tracking: 0.72pt, after: 1pt),
  title: (size: 22pt, baseline: 24.5pt, weight: 700, tracking: -0.55pt, after: 7pt),
  byline: (size: 8.6pt, baseline: 11pt, weight: 500, after: 11pt),
  lead: (rule-gap: 9pt, rule: 0.4pt, after: 12pt),
  heading: (sizes: (9.8pt, 9pt), baseline: 12.4pt, weight: 600, number-gap: 6pt, above: 10pt, below: 2pt),
  list: (marker-size: 4.3pt, body-indent: 5.7pt, item-gap: 3pt),
  figure: (supplement: "Fig.", gap: 5pt, clearance: 12pt),
  caption: (size: 7.1pt, baseline: 9.2pt, label-weight: 700, separator-gap: 0.35em),
  table: (size: 7pt, baseline: 8.6pt, header-weight: 700, inset: (x: 3pt, y: 2.9pt), heavy-rule: 0.8pt, light-rule: 0.4pt),
  note: (size: 6.6pt, baseline: 8.4pt, above: 4pt),
)

// Deep merge: values in `over` replace those in `base`; nested dictionaries merge key by key.
#let merge(base, over) = {
  let out = base
  for (k, v) in over {
    let b = base.at(k, default: none)
    out.insert(k, if type(v) == dictionary and type(b) == dictionary { merge(b, v) } else { v })
  }
  out
}

// The theme in force, set by report(); helpers called from report content read it in context.
#let theme-state = state("specdeck-report-theme", default-theme)

// Text arguments for a style with TeX-like line metrics: with these edges, baseline distance = size + leading.
#let face(style) = (size: style.size, top-edge: 0.8em, bottom-edge: -0.2em)
#let leading(style) = style.baseline - style.size
