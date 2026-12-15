// Copy this file into a new report workspace and replace the placeholders.
// The imported package supplies the house style; this file supplies your content.
// Rename, add, or remove sections to suit the evidence and the user's request.
// Put figures in figs/ beside this file (spectra: sh <plugin>/scripts/pdf figures figures.json).
// Uncomment only examples you use.
#import "@local/specdeck-report:0.1.0": *

#show: report.with(
  kicker: [Sample or topic],
  title: [Report title],
  // Optional metadata; remove any fields you do not need.
  byline: [Author or attribution],
  date: [Report date],
  credit: [Source report ID · revision],
  // Optional full-width opening figure:
  // lead: image("figs/overview.svg"),
  // lead-label: <fig:structure>, // Cite with @fig:structure.
  // lead-caption: [#claim[Main point.] Explain what is shown and any limitations.],
)

[Replace with a concise summary of the findings and their confidence.]

= Findings and evidence
[Explain the findings using the report's evidence. Distinguish observations from interpretations.]

// Optional column figure. Cite it in the text with @fig:evidence.
// #figure(natural(image("figs/evidence.svg")),
//   caption: [#claim[Main point.] Identify the data, units, and display treatment.]) <fig:evidence>

// Optional full-width figure. Cite with @fig:comparison.
// #wide-figure(natural(image("figs/comparison.svg")),
//   caption: [#claim[Main point.] Explain the comparison.],
//   label: <fig:comparison>)

// Optional table. Replace headings and cells; cite with @tab:evidence.
// #datatable(columns: 3,
//   header: ([Observation], [Evidence], [Interpretation]),
//   [Observation text], [Measured value and units], [Supported interpretation],
//   note: [Relevant uncertainty or qualification.],
//   caption: [Evidence summary.]) <tab:evidence>

= Uncertainties and conclusions
[State what is supported, what remains unresolved, and any relevant limitations.]

= Data used
[Identify the source report and revision, experiments, and any processing used for this PDF.]
