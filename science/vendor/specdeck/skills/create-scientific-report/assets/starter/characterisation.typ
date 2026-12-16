#import "@local/specdeck-report:0.1.0": *

// Empty placement example: replace the slots with scientific content.
// Normal text flow; no stretchable spacers or forced page/column breaks.
#show: report.with(
  kicker: [Characterisation report · <sample>],
  title: [Characterisation of <compound>],
  kind: [Characterisation report],
  // lead: grid(columns: (auto, 1fr), gutter: 5mm,
  //   natural(image("figs/structure.svg")),
  //   context {
  //     let t = theme-state.get()
  //     set text(font: t.fonts.serif, ..face(t.body), number-type: t.body.numbers)
  //     set par(justify: t.body.justify, leading: leading(t.body))
  //     align(left)[Characterisation paragraph.]
  //   }),
  // lead-label: <fig:structure>,
  // lead-caption: [#claim[Numbered structure.] Numbering and stereochemical scope.],
)

= Summary
// Short scientific summary; cite @fig:structure, @tab:nmr and the overview spectra.

// Optional table. Its source location and placement determine its column.
// #datatable(columns: 4, header: (...), ..., caption: [...]) <tab:nmr>

= How the structure was established
// Start here immediately after the summary; continue naturally across columns.

== Counting the parts
// Scientific discussion.

// Bottom floats stay within a column. Check their columns and reading order after building.
// #figure(natural(image("figs/protons.svg")), placement: bottom,
//   caption: [#claim[¹H NMR spectrum.] ...]) <fig:protons>
// #figure(natural(image("figs/carbon.svg")), placement: bottom,
//   caption: [#claim[¹³C NMR spectrum.] ...]) <fig:carbon>

== Connectivity
// Continue with the relevant evidence and figures near their first mention.
