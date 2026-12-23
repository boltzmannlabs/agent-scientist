# Bill dimensions in the Palmer Archipelago

## Why this figure works

A downward line through all 342 complete records conceals an upward line within each species. The drawing identifies the two measurements. The plots preserve the coordinates, indicate all shared positions and show how grouping changes the fitted relationship. The last panel tests whether the sign changes in any of three observed seasons. Keep this logic when adapting the design. Choose a comparison justified by the new study.

## Run from the skill directory

Use Python ≥3.12 with matplotlib, numpy, pandas and pypubfigs. Keep [the template folder](../templates/bills/) and [journal profiles](journal-profiles.csv) in their relative locations. Rendering uses a local data extract and requires no network.

```bash
python templates/bills/figure.py --journal nature --out results --detail
python templates/bills/figure.py --journal nature --compact --out results
python templates/bills/figure.py --journal science --out results
python scripts/preflight.py results/bills_nature.pdf --journal nature --panels abc \
  --caption results/bills_nature.caption.txt --alt results/bills_nature.alt.txt --out results/check
python templates/bills/check_proof.py results/bills_*.pdf --detail results/detail.pdf
```

Each command to [figure.py](../templates/bills/figure.py) writes a print PDF, grouped SVG with editable text, preview PNG, caption, alt text and two shared tables. In the SVG, find `split-Gentoo-22` to locate a mark by its public sample key. Its title lists both adults at that position. Exclude private identifiers from SVG markup, tooltips and metadata when adapting the example. The SVG uses local fonts. Check it on the receiving machine. Use `--data-only` to replace the schematic with a second plot. Both Science profiles always do this. The compact version uses the narrowest supported width ≥85 mm, including 121 mm for `science`. [Check editorial eligibility separately](journals.md).

## Read the exported evidence

[check_proof.py](../templates/bills/check_proof.py) uses PyMuPDF ≥1.25.3 and reads the CSV from this skill. Keep each generated PDF with its SVG, caption and alt text. The checker recalculates results without the plotting code, recovers coordinates from the printed axes and checks point shapes, colors, multiplicities, fitted endpoints and public SVG keys. [read_panels.py](../templates/bills/read_panels.py) aligns text with nearby species symbols, recovers all 16 markers and stems from their scales and matches the two guides to the drawn mandibles. The script also checks selected text claims, units, the SVG title and description, and flat patches over observations. The drawing still needs comparison with the biological source.

The fits and white backings sit behind the observations. In the `--detail` panel, ten individuals occupy nine positions. Samples 22 and 33 share an exact position. Sample 53 lies 0.1 mm lower. This post hoc window illustrates overlap. Its exported CSV includes every record inside the stated limits. `--detail results/detail.pdf` on the checker independently tests the detail positions, labels, CSV, caption window, alt text and SVG description. The analysis uses the complete study.

Adapt the [proof review](proof-review.md) to new work. Apply this particular reader only to outputs of this template. A changed font, a different PDF writer or a valid paraphrase can require inspection.

## Trace records and estimates

- [measurements.csv](../templates/bills/measurements.csv) retains all 344 source rows. The joint key is study season, species and individual. Sample number is unique within species. Two incomplete adults remain in `observations.csv` with `included=False`. The 342 complete observations occupy 338 positions. For example, Gentoo samples 22 and 33 both have length 45.1 mm and depth 14.5 mm. One ring marks their shared position. Both contribute to the fit.
- [measurements.py](../templates/bills/measurements.py) computes descriptive Pearson correlations and ordinary least-squares fits with intercept on joint complete cases. `estimates.csv` includes used and excluded counts, coefficients and observed length ranges. Lines stop at those limits. All seasons combined give r = −0.24 overall and +0.39, +0.65 and +0.64 within Adélie, Chinstrap and Gentoo respectively. The sign pattern persists within each season. Sampling included breeding partners. Treat the observations as records and seasons as subsets. The figure makes no independent-replicate, causal or inferential claim.
- To verify the input, obtain [the pinned raw CSV](https://github.com/allisonhorst/palmerpenguins/blob/8957207b78d6ccd1b4654a9dd9c9041b657478ab/inst/extdata/penguins_raw.csv) and run `python templates/bills/measurements.py /path/to/penguins_raw.csv`. The script checks the byte digest and every selected value, including missingness. The full repository gallery also provides independent PDF and R checks.

## Credits and scope

Kristen Gorman and Palmer Station LTER collected the [CC0 data distributed by palmerpenguins](https://allisonhorst.github.io/palmerpenguins/). See [Gorman, Williams and Fraser (2014)](https://doi.org/10.1371/journal.pone.0090081) for the study design and [Horst, Hill and Gorman (2020)](https://doi.org/10.5281/zenodo.3960218) for the package. This descriptive reanalysis is a teaching example.

[anatomy.py](../templates/bills/anatomy.py) draws an original schematic with vector paths based on the package’s bill landmarks and [Australian Museum species description](https://australian.museum/learn/animals/birds/adelie-penguin/). Neither the silhouette nor palette represents measurements of a particular individual. The CC0 statement applies to the data. OpenAI Codex (GPT-6) assisted with code, analysis, layout, drawing and text. The example has no claim of human scientific review or editorial clearance. Replace example-specific credits and disclosure with the actual details for each new figure.
