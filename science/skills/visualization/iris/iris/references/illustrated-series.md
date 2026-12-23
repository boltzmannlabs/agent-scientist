# Illustrated research figures and their supplements

Use this when several investigations, models or species have to share one page, when the reader must reconcile a compact finding with its evidence, or when asked for figures like the [Yoon et al. preprint, version 1](https://www.biorxiv.org/content/10.64898/2026.12.17.774882v1.full.pdf). This is a guide to composition. Keep the user's data, **ggpubfigs** or **pypubfigs** palette and placement requirements. Develop new artwork from the current subject. For a single comparison a small drawing beside a plot can be enough.

## Pick the reading order from the question

Sketch at the final width. Try the strongest comparison first, a common overview followed by tests, and independent cases with local evidence. Give the winning layout enough space for the most demanding example. If the reader needs a second page, decide what the first must establish on its own.

| Reading task | Arrange the evidence | Check before export |
|---|---|---|
| Follow a transformation | One horizontal overview. Under it, parallel rows of source, detail and consequence. Label the operation over the transition and put quantities under the objects. Bracket stages with a common actor or unit. | State when the unit changes. A count of objects and a count of events are different denominators. A link of correspondence has no arrowhead. |
| Compare illustrated cases | Start each case with a short subject label and its distinguishing anatomy. Show the feature or rival states. Finish with the closest quantitative test. Use a common baseline for comparable plots. | Can the reader recover the question, comparator and result without leaving the case? Reserve a shared key for recurring marks. Give each novel symbol a local label. |
| Read several tests of a claim | Pair each test schematic with its own result. Make room for negative, incomplete and control outcomes. A full-width overview or time series can connect narrower plots. | Keep a proposed step visually distinct at the point of inference. Check whether agreement could also arise under a competing explanation. |
| Audit a measurement | Put an untouched observation or a traceable derived outline beside the measurement definition. Register a row of images, landmarks or feature calls with a matrix or plot by ID. | Reconcile the source coordinates, true scale, cell, summary and denominator. For a primary image retain the acquisition file, transformations and scale. A schematic cannot stand in for an absent observation. |

### Use the space inside each panel

- Start with a white field, small bold panel letters, neutral fine outlines, short direct labels and open quantitative axes. Use whitespace, shared baselines and occasional hairlines to separate groups. Spend area on the evidence before adding a frame or a title. Keep the intended venue's type sizes, line weights and panel case.
- Use light neutral context, one role for the focal feature and a second when it distinguishes a comparator. Repeat the same shape, name or short ID at the result. A small organism key is useful when the reader has to find that organism again on a different page. Remove it when it duplicates an unambiguous label.
- Derive a callout from the actual selected edges. Run two light, uncrossed rules to the enlarged view. Show the new limits and units. Distinguish enlargement from a new observation. An expanded feature or normalized specimen needs a scale disclosure.
- Put labels next to the ends of lines when possible. Reserve a label gutter, order the labels by the final visible values, and shift the **labels** to fit. Preserve the endpoint and connect it with a short leader. Mark ties, gaps and censored observations explicitly.
- Use shared axes for comparisons of magnitude. For a tighter local range retain a common ruler with the selected span and show a common-scale comparison as well. Keep repeated icons the same size when they indicate identity. Scale them from data only when geometry is the measurement.
- For a heatmap, freeze the row and column keys before ordering. State the ordering statistic and direction, give a signed or quantitative scale and carry selected cases into a labeled detail. Separate zero, unknown and inapplicable cells. When an aggregate hides an exception, show the individual marks or an indexed companion view.

### Combine different tests in one row

In the [three-study example](https://github.com/JLSteenwyk/iris/tree/main/examples/scientific-plotting/three-studies) the flower column ends with counts, maize with paired differences, and oak with rank connections. Readers can compare the structure of the questions. The values have different units. Avoid a common axis, a shared numeric legend or rules running between unrelated axes. Give each case its own baseline, unit and sample size.

1. Divide the available rectangle with [`Box.split`](../templates/plates/series.py). At 183 mm, 1.5 mm outside margins and two 6 mm gaps leave three 56 mm columns. Reserve more width for a dense assay or longer taxon names. At 89 mm stack whole cases.
2. Use `case_header(canvas, box, subject, count, cue)`. The optional illustration function receives a canvas and a square in millimetres. Simplify its internal features at that size. The helper returns the remaining box. Show a larger view below whenever the relationship matters more than recognition.
3. Attach dimensions to the actual geometry and put the example ID on both sides of the comparison. State how the example was chosen. A physical resize changes the length scale. Recompute the transformation and verify it at the new placement.
4. Align transitions across columns when the contents fit. A short rule can separate a worked measurement from the full set of records. Keep color meanings local when the cases differ. Repeat specimen IDs and directional conventions. If a symbol changes meaning between studies, define it again locally.

## Build the companion at the same time

Keep one source table for both figures. Persist the group, specimen, panel, raw value, transformation, unit, selection rule and plotted location. Use a specimen ID in the drawing and beside the result. Reuse that ID and its geometry in the companion. If there is a counterexample, missing control, tie, discrepancy or close decision, show what it does to the conclusion. Include illustrative extremes only with a stated rule and the full distribution.

**Read both ways.** Begin at an ordinary point and find the underlying record. Then choose an exception in the supplement and recover its place and effect in the main figure. Check every transformation after sorting and each count after filtering. Rerun after changing a result. Headlines, callouts, intervals, captions and alt text should follow. At single-column width, stack complete cases or split across figures. Keep the measurement and its control together.

## Worked pair with 70 real leaves

From the skill directory with the [renderer dependencies](../requirements.txt) installed, run

```sh
python templates/leaf-series/plate.py --out leaf-figures
python templates/leaf-series/verify.py leaf-figures
```

Open `cases/figure.pdf` and `companion/figure.pdf`. Each folder includes an editable SVG with specimen labels, a PNG, caption, alt text, source keys and a preflight report. Find `06-08` in the upper middle case, the worked calculation, row 06 column 08 of the matrix and `measurements.csv`. Now compare the ends of the six rank plots with the middle. In each group, both measures pick the same two extreme leaves. Ten of the 70 specimens change rank within the ranges. There are no tied ranks in these data. The [proof reader](../templates/leaf-series/verify.py) triangulates the hull separately and checks the saved vector areas, printed positions, cells and rank lines.

- [Measurement code](../templates/leaf-series/measure.py) retains all foreground pixels and holes. The hull encloses the outside corners of square pixels. The percentage is 100 times foreground area divided by hull area. The comparison is the table percentage minus this independent calculation, in percentage points. Small differences do not establish that either implementation is erroneous.
- [Page composition](../templates/leaf-series/plate.py) uses the [physical layout helpers](../templates/plates/series.py). `Box.split` allocates weighted rows or columns after gutters. `bracket` groups stages. `expansion` joins a selected interval to its detail. `end_labels` preserves order while separating nearby labels. Reuse these components for a different subject. Replace the measurement and the biological drawing together.
- For comparable binary masks, copy the [input folder](../templates/leaf-series/input/) and pass `--input PATH`. The worked layout expects six groups in first-appearance order, two to sixteen records per group, two-digit IDs and fractions in `(0, 1]`. Each row has a species label and the SHA-256 of its single-frame, 1-bit `group-specimen.tiff` in `masks.zip`, with nonzero foreground. Include the data credit in `CREDIT.txt` inside the archive. Review the common axis, tie handling, label lengths and lane capacity for new data. Revise the layout or split a crowded group. Use different landmarks for width, length or other measurements.
- Data are from [Silva and Marçal, UCI Leaf](https://doi.org/10.24432/C53C78) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The example retains all specimens of six selected classes, original binary masks under shorter filenames and a reformatted subset of the table. The class labels follow Table 1 in the archive's `ReadMe.pdf`. The six classes were chosen to illustrate contrasting shapes. Limit comparisons to the supplied specimens.

## Visual reference by figure

These are observations about layout in [Yoon et al., *Scaling agentic discovery reveals anomalous biological phenomena*, bioRxiv v1](https://doi.org/10.64898/2026.12.17.774882). Page numbers below count PDF pages from one. Use the reference to select a reading task. Scientific claims and drawing geometry must come from the new study.

| Figure | PDF page | Useful device |
|---|---:|---|
| 1 | 5 | One overview followed by aligned source-to-detail rows, with counts attached to stages. |
| 2 | 7 | Small task diagrams above their metrics. Shared temporal landmarks carry into a wide event trace. |
| 3 | 11 | Each proposed relationship sits close to its measured evidence. Local keys map labels and controls to image lanes. |
| 4 | 13 | Direct line labels and coordinated small multiples lead into a dense matrix and a selected subset. |
| 5 | 18 | Six independent cases in two rows. Each subject, drawing and nearby result form one reading unit. |
| S1 | 43 | Correspondence from positions to equal-width cells, followed by individual observations and summaries. |
| S2 | 44 | An illustrated classification rule precedes its frequencies and sensitivity to the cutoff. |
| S3 | 45 | Pictorial column headers distinguish methods. Retain their identities across several metrics. |
| S4 | 46 | Put the reference expectation on the plot and show the controls together. Account explicitly for off-scale observations. |
| S5 | 47 | Register related tracks to a common landmark. Identify widened features and changes of coordinate unit. |
| S6 | 48 | Keep lower bounds, ranges and observations distinct. Identify repeated images and any changes of lane order. |
| S7 | 49 | Link a selected region to a larger view. Use terminal labels and numeric cells for close comparisons. |
| S8 | 50 | Define ordered levels once and compare outcomes on aligned scales. Put the specificity check alongside its result. |
| S9 | 51 | Reuse subject keys to connect the first three cases to detailed tests and explicit expectations. |
| S10 | 52 | Reuse the remaining keys and allot different row heights according to the supporting evidence. |
