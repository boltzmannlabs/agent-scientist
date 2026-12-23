# Individual observations and information density

Start with a reader's task. Can they find one individual's measurement, compare it with its peers and see why it contributes to the result? A dense figure earns its space when the reader can do all three without repeatedly looking up a key.

## Design one record and one row

1. Identify the observational hierarchy, e.g., plant → tissue → read, or fruiting body → spore. Count biological units separately from subsamples. Use the study design to decide independence. Preserve the original IDs and explicit measurement status.
2. Pick a stable key for each mark. A spore number repeats across bodies, so use `(body, spore)`. Check uniqueness and join cardinality before sorting. For paired data join on ID and audit unmatched records. Never match by incidental file order.
3. Work one real row by hand. Derive the geometry, dot position, label and summary contribution from the same record. Compute statistics at full precision and round only for display. Generate sample sizes, denominators and factual titles from the filtered records.
4. Expand the row with one shared order and common quantitative scales. Use a single function to map values to positions in all aligned tracks. Reserve the label gutter separately from numeric limits. When rows need extra height for ties, derive the vertical center once for every track.
5. Verify one ordinary row, a reversal or outlier, and a missing or tied case when present. Shuffle input rows and confirm identity survives. Compare the set of plotted keys to the eligible source keys. Explain exclusions.

## Preserve the evidence

| Layout | What one mark means | How to protect the comparison |
|---|---|---|
| Drawing as a measurement | One record drives the measured dimensions or landmarks of one glyph. | Calibrate like dimensions together. Add a position-based plot for precise comparisons. Use the same ID on both. |
| Paired measurements | Two marks linked within a unit. | Use shape or labels for condition. Separate near ties perpendicular to the value axis. Retain singletons as unpaired and report the number of complete pairs. |
| Nested measurements | Several labeled marks occupy a parent row. | Show the parent ID and a clearly labeled within-parent summary. Avoid treating subsamples as independent replicates. |
| Counts and proportions | Each numerator has a specific denominator. | Show both beside points or segments. Pool by summing counts. A mean of fractions gives different weights. If a denominator is zero the fraction is undefined. |
| Many specimens or features | Each dot, cell or line corresponds to a key or an explicitly defined bin. | Use aligned small multiples, common bins, or a detail panel. If pooling or sampling is necessary, state the rule, show totals and retain the full data in a companion table. |

In [the spore example](../templates/spores/simulated.csv), G3 spore 2 has axes 9.6 and 4.8 µm. The enlarged drawing, column 2 ellipse and point 2 at 2.00 all use that record. P3 spore 4 lacks a width. Its cell retains the known length as 10.5 × NA. There is no ratio point, and the median uses four values. The ratio range line joins the extremes within each row. It represents neither time nor statistical uncertainty.

To check the saved figure from either template, run `python templates/spores/check_plate.py path/to/spores.pdf` from the skill directory with PyMuPDF installed. The [independent checker](../templates/spores/check_plate.py) measures both diameters relative to the 5 µm scale bar using stroke centerlines. It matches each numbered dot to the printed ticks, checks the range and median, and traces the highlighted example through the enlargement. Tolerances are 0.02 µm for dimensions and 0.001 for ratios. These bounds accommodate vector export rounding in this layout. Reassess them after changing the artwork or device. Inspect the schematic cap views separately.

### Collisions and gaps

- Render at the target dimensions. Measure mark widths including text, outlines and emphasis rings. Sort by value then stable ID. For close or tied values, reuse a vertical lane only after a full symbol width clears. Center occupied lanes on the row and let row height grow. Keep the numeric coordinate exact. See `position()` in [R](../templates/spores/plate.R) or [Python](../templates/spores/plate.py).
- With two quantitative axes, preserve both coordinates. Use a count at an exact tie, a magnified region, or an ID-linked detail table. State any displacement or aggregation. A transparent cloud can still hide multiplicity.
- Keep true zeros, below-detection observations, missing values and excluded observations distinct. Leave missing positions visible when the design defines them. Break lines across unobserved intervals when interpolation is unwarranted.
- Move labels out of thin or empty segments. Use adjacent columns when printing every number on its point would hide the data. Align numerators and denominators with the same row as the marks.
- For scatterplots try fits beneath observations. Keep opaque backing below the data and interrupt a fit inside a shared-position ring. Compare both the crowded region and the full trend at print size. When nearby records still merge, show a labeled detail with the original coordinates, every record in an explicit window and the selection rationale. Retain the full population in the main view.
- Recover marks from the rendered page as well as the vector paths. Check the layer order, filled shapes, clips and masks over every suspicious region. The [visibility screen](proof-review.md#automated-checks-on-a-new-study) can locate featureless patches. A clear patch of ink alone cannot establish the correct identity.

## Link an optional screen view

Keep essential evidence legible in print. For an exploratory SVG, group all objects for one observation under a stable ID, label the group with the values and units, and let keyboard focus and hover reveal the same information. Test a missing record, a tie, and the static fallback. In [the Python spore plate](../templates/spores/plate.py), `save_svg()` groups a shape, point and number. Open the saved SVG directly in a browser to try it. Image previews may disable interaction.

## Spend space on comparisons

Sketch a single row at final width before repeating it. Give the largest continuous area to the main comparison. Place IDs once, then align drawings, individual values, a summary or control, and exact counts across the same rows. Use light rules or subtle alternating rows only where they help the eye keep its place.

**If sparse**, use space to reveal a missing comparison, denominator, alternative explanation, measured landmark or individual exception already present in the evidence. **If crowded**, first remove repeated keys and superfluous borders, then simplify secondary drawings, move exact values into aligned columns, and finally split by a meaningful group or provide a detail plate. Preserve comparable limits and labels. Avoid adding a panel that repeats the same summary without revealing anything new.

Read the saved output at three distances. At thumbnail size identify the main comparison. At print size read labels, find an exception and recover a denominator. At high zoom check clipping, individual marks, scale and attachment points. In grayscale, verify that group, status and identity survive.
