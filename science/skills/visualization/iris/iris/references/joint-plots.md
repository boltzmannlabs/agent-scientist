# Illustrated axes, marginal counts and individual records

Use this layout when a joint position hides multiple records, or when the reader needs both the relationship and the distribution of each variable. A familiar scatterplot with no additional reading task can stand alone.

## Try the complete example

Run from the iris directory after installing [the full renderer dependencies](../requirements.txt) with `python -m pip install -r requirements.txt`. Each render needs a fresh output folder.

```sh
python templates/joint/plate.py --out iris-proof
python templates/joint/verify.py iris-proof/183
python templates/joint/verify.py iris-proof/89
python templates/joint/plate.py --id 073 --focus --width 183 --out cross-species
```

Open `iris-proof/index.html` locally. Start at 102. Matching by lengths returns 102, 115 and 143. Switching to widths returns 102, 112 and 143. Only 102 and 143 match on all four measurements. Select 115 alone and return to lengths. Repeat with 073 and 124, a pair from different species. Use the field selector for either individual measurement or a complete coordinate. Clicking a bar lists all its members. The table, guides and selection derive from the same stable IDs.

The [iris example](../templates/joint/iris.csv) contains the corrected UCI measurements with row IDs and standardized names. Credit R. Fisher (1936), [Iris](https://doi.org/10.24432/C56C76), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Of 150 rows, 51 share a length position with another record. Adding the two widths distinguishes every member of 23 of the 24 tied groups. This says nothing about predictive accuracy on new flowers.

## Draw three related views

1. Show enough of the organism to locate the part. Choose the view, identify the attachment and tip, and connect the label to the returned landmark. For the iris the upright petal and spreading sepal are visible on the [whole flower](../templates/plates/iris_art.py).
2. Isolate the part beside the label. Retain the identifying contour and distinguishing feature. Here the flattened schematic clarifies the organ measured. It is not a crop or a calibrated specimen.
3. Reuse that outline without secondary texture as a compact key beside the axis. The [drawing function](../templates/joint/keys.py) transforms both endpoints and rotates the key with its axis. A length ruler spans base to tip, a width ruler spans opposing margins. Compare the two at final size without color. If an icon cannot be recognized, enlarge it or rely on a direct label.

Preserve a measured outline with one isotropic scale. Show the scale of a true enlargement and the bounds of its parent region. When switching views, keep two landmarks and give the direction of rotation. When switching variables, carry only the subject ID. Coordinates and axes must change with the measurement.

## Fit a new study

Copy [iris.json](../templates/joint/iris.json). Supply a CSV with stable public IDs, a grouping column and four **discrete** numeric measurements. Map column names under `id`, `group` and the four `axes` entries, in first x, first y, second x, second y order. Label both panels. The mapping under `groups` fixes one to three raw codes, their short labels and their order. Supply the actual units and credit. Keep identifiers short enough for the printed table.

**Remove the illustration field for other subjects.** Plain labels are the safe fallback. A custom drawing needs its own validated landmarks, view transform, stubs in [plot.py](../templates/joint/plot.py) and drawing checks. The supplied iris setting assumes petal and sepal lengths followed by their widths in centimetres. Never attach it to another subject.

```sh
python templates/joint/plate.py --data study.csv --settings study.json --id S07 --out study-proof
python templates/joint/verify.py study-proof/183 --data study.csv --settings study.json
```

- Set each `step` to the recorded increment measured from zero. A tick spans an integer number of steps. Decimal arithmetic rejects off-grid values. Negative values are supported outside the iris example. Reduce label length or widen the design when the final text does not fit. For high-resolution continuous observations, design explicit bin edges or a density view and a separate record index. Do not round to force a fit.
- The example compares the **same complete cases** across both plots. A blank numeric field excludes the row everywhere and records the ID and missing columns. Malformed values and duplicate IDs stop the build. If dropping rows changes the science, choose another design and show the missingness. Never use this template to imply that incomplete records were measured.
- The projections and margins keep each axis direction and transformation. Align the upper count axis with the left spine and the right count axis with the bottom spine. Separate the scales with a gap along the shared line. Margins count records at each measurement. Each of four sums must equal the complete denominator. A split mark encodes group presence. Its pieces do not encode proportions. Repeated members remain in the index. Use separate facets or larger details when an individual mark would be too small.
- By default the first unresolved tie in ascending first-coordinate order is shown, otherwise the first tie or first position. Use `--id` to choose explicitly. The printed table shows up to three sorted IDs. The HTML and JSON keep every member, including all excluded IDs and reasons. Use shareable inputs only.
- The default 183 and 89 mm layouts reflow by moving intact panels. The narrow illustrated proof is 218 mm tall. For a shorter venue split the figure or use a wider placement. Check the [target profile](journals.md) before submission. PDF embeds fonts, SVG retains editable text. Each width includes a caption, alt text and `marks.json`. Rebuild the reader with the figure after every revision.

The [independent reader](../templates/joint/verify.py) uses printed ticks to reconstruct positions, checks bar geometry and membership, and reconciles printed records with the input. Inspect exported art, overlap, control visibility, reading order and the rationale for exclusions separately. For a manuscript use [preflight](journals.md#preflight-the-actual-pdf) with `--vision` on the saved PDF. The plot uses a fixed default. Pass `--palette NAME` to apply a named mapping. The report in `colors.json` checks contrast without ranking alternatives. Only the bundled example without an explicit palette offers a palette switcher. For a color vision review, run `scripts/figure_proof.py` on the saved PDF from the separate `colorblind-friendly` skill.

## Design references

These are observations from collaborative 2026 Arc papers. The example uses independent drawings and data.

| What to examine | What to try |
|---|---|
| [Moon et al., Fig. 5j–k](https://www.nature.com/articles/s41467-026-72227-9#Fig5) and [Fig. 2b, e–f](https://www.nature.com/articles/s41467-026-72227-9#Fig2) | Explain the two axes locally. Carry a selected matrix column into a distribution with a count. |
| [Brixi et al., Fig. 2f–h](https://www.nature.com/articles/s41586-026-10176-5#Fig2) and [Fig. 4b–d](https://www.nature.com/articles/s41586-026-10176-5#Fig4) | Register small drawings with comparisons. Distinguish positional enlargement from a change of representation. |
| [Hiraizumi et al., Fig. 2b–f](https://www.nature.com/articles/s41586-026-10903-y#Fig2) | Preserve identity as the view rotates or detail falls away. |
| [Widatalla et al., Figs. 2d and 3](https://www.nature.com/articles/s41592-026-03137-3#Fig2) | Give comparison marks neutral context. Keep the example above its distribution as a single unit. |
