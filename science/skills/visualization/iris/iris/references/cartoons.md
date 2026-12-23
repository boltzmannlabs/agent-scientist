# Cartoons and evidence

The [Genome Gazing catalog](https://conjectures.claude.com/genome-gazing) provides examples of this approach. In [#92](https://conjectures.claude.com/genome-gazing/92), repeated exon blocks make the shuffled-order control legible. In [#2](https://conjectures.claude.com/genome-gazing/2), the gap in a read explains the quantity on the axis. Design an original drawing for the current evidence using the project's ggpubfigs palette. The templates run offline. For unfamiliar subjects use [Biological illustration](illustration.md) to check anatomy and construct the drawing.

For several biological cases on a page, use [Illustrated research figures and their supplements](illustrated-series.md) to plan the overview, small comparisons, image evidence and supporting panels together. Reuse a subject key when it lets the reader find the corresponding control or detailed view.

## Choose the smallest drawing that explains the test

| What the reader needs | Composition | How to connect the evidence |
|---|---|---|
| Which feature was counted? | Row-aligned glyphs and a shared quantitative axis | Put a tiny sequence, domain arrangement, or sample silhouette in the label gutter at the exact y coordinate of each row. |
| What differs between two systems? | Matched rows or columns | Keep the reference and variant aligned at a common landmark. Change only the relevant part. Repeat the change beside the effect estimate. |
| Which explanation fits several observations? | Wide mechanism above one or more tests | Use the upper area for the transformation. Below, put the most direct comparison first and a control, alternative, or individual variation beside it. |
| How does a feature vary among individuals? | Enlarged measurement key above aligned specimens and points | Carry one ID through the key, a measured glyph and its value. Preserve the identity of every other record using the same rule. |
| Where does a signal occur? | Feature track and quantitative track sharing x | Use the same coordinates, orientation, and limits. Mark any omitted span in both tracks. Keep cartoons with arbitrary spacing off a numeric axis. |

If a diagram does no work beyond naming the organism, give that space to the data. If a plot needs only a small visual key, keep it inside the figure near the marks. At single-column width, stack vertically and align left edges. Do not reduce a full-width plate until the labels fit.

## Draw the comparison

- Start from the object that defines the unit. Use rectangles for exons, a thin baseline for intervening sequence, arcs for junctions, and repeated segments for repeats. In other fields, the same logic applies to a section through a specimen, the parts of an apparatus, or a sampling transect.
- Anchor identical parts to the same coordinates. Write a small drawing function for a repeated feature, then reuse it for a reduced glyph in the plot. Remove detail at small sizes before reducing line weight. Place the label at the object or at the end of a short uncrossed leader.
- Choose one encoding per meaning. Color can identify a form, shape can identify a tissue, and a broken outline can qualify a prediction. A dashed predicted state needs a local explanation. Do not also use the same dashes for missing observations or a null expectation in that context.
- Check the semantics of every arrow. A reaction, a time step, a spatial correspondence and an inferred evolutionary relationship are different claims. Use aligned objects, brackets, or undirected connectors for comparisons. Label an uncertain route where the inference begins.
- Keep symbol counts and distances literal when they encode data. Otherwise label the drawing schematic and state what is illustrative. A structure prediction needs a source or a schematic label. A branching cartoon should never imply unsupported topology, support values, or elapsed time.

## Implement without drawing over data

In matplotlib, reserve a subplot or margin for art. Use patches, paths and text in axes coordinates for free drawings. To anchor a row glyph just outside a plot, use `ax.get_yaxis_transform()` (x in axes units, y in data units), reserve the gutter, and disable clipping only on that glyph. Keep observations and thresholds in data coordinates.

In R, use ggplot2 layers for data and `grid` viewports for the surrounding illustration. For aligned row drawings, reserve a plot margin and use `geom_rect()` and `geom_text()` with the same y mapping. If using `clip = "off"`, check that every observation lies within the intended limits. For more complex drawings, use a separate panel with the same y limits and expansion. Align the plot regions themselves. Tick labels and axis titles change the outer widths.

Set type and stroke widths at output size. Start near 0.6–0.9 pt for outlines and use finer strokes sparingly. Use a consistent sans serif face, bold panel letters, regular-weight labels and generous gaps between unrelated parts. Keep the plot scales visible. Place headings, keys and footnotes outside data limits.

## Single-column example

The [R](../templates/rows_template.R) and [Python](../templates/rows_template.py) starters place coating sketches in the label gutter. The one gap identifies the broken coating. Gap width and layer thickness are illustrative. Both versions reserve the entire 0–100% axis for wear frequencies. The counts beside the bars make unequal denominators visible. For observational groups, describe the frequencies without inferring that the gap caused the wear.

## Matched specimens and a molecular hypothesis

The [R](../templates/evidence_template.R) and [Python](../templates/evidence_template.py) starters use the same synthetic counts. Each row is one plant, with two tissue samples. Each informative read covers both flanking exons and is classified once. This definition would need reconsideration for short junction reads.

- **a** shows a generic plant. The circle and square identify the two sampled tissues and recur on each individual pair. The plant clarifies the sampling design.
- **b** shows the two RNA forms. The central exon is assumed to be coding and in frame. Translation is hypothetical, so the protein outlines and arrows are dashed. The measured quantity concerns RNA.
- **c** reuses the exon symbols. Each segment is the sum of reads for that form divided by all informative reads in that tissue. Deeper samples contribute more weight.
- **d** shows each plant's two inclusion fractions and the exact counts beside them. The connector pairs samples from one plant. A reversal is visible even though the pooled fractions differ. Panels c and d use the same records and provide two views of one comparison.

These examples move counts outside narrow or empty segments. For near ties, the two symbols separate vertically while their percentages stay fixed. The height grows to accommodate additional plants. Split large sets across aligned panels before the figure exceeds the page. The template expects paired samples with positive denominators.

## From surface to individual measurement

The spore plate in [R](../templates/spores/plate.R) and [Python](../templates/spores/plate.py) answers three questions. Which structures define the two groups? How is the ratio measured? Do individual values overlap? Two original underside views with magnified details answer the first. An enlarged spore with dimension brackets answers the second. Aligned scaled shapes, numbered points and within-body medians answer the third. The drawings of caps and insets are schematic. Only the repeated ellipses in c share the 5 µm scale bar. See [Individual observations and information density](observations.md) for the mapping and checks.

## Before delivery

Cover the caption. Can the reader identify the measured object, the comparison, and which step is inferred? Then hide the cartoon. Do the data still support each heading? Look for a counterexample, missing control, or denominator change that the illustration might conceal. Qualify the heading or revise the composition wherever the two readings disagree.
