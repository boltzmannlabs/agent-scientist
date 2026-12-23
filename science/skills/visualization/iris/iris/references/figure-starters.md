# Drawing with data

For a main figure with several illustrated cases and a companion matrix, see the [worked series](illustrated-series.md#worked-pair-with-70-real-leaves). It uses a separate two-figure script and includes the real masks and table. The commands below render individual plates.

## First proof

Run from the `iris` folder or use absolute script paths. Keep scripts, assets, templates and references together. Work in a project directory, separate from the installed skill. Use an existing Python 3.12+ environment when possible. For a fresh local environment on macOS or Linux, replace the two paths in the first two lines.

```sh
S=/path/to/iris
cd /path/to/project
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r "$S/requirements.txt"
python "$S/scripts/figures.py" paired --journal nature --width-mm 89 --out first-proof
```

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\python.exe` in place of `python`. Paths can contain spaces when quoted. The renderer uses a noninteractive backend. The examples need no downloaded study data. See [package setup](style.md#setup) for native R. First check the actual project dependencies.

Open `first-proof/figure.pdf` at its intended size. Look at the incomplete unit, the counts and the direction of the difference. Compare `units.csv` with `records.csv`. The SVG has editable text and named groups. Every generated folder is new. Use another name for revisions.

### If you have the offline example gallery

Choose **Download editable project**, unzip it and open `START-HERE.txt`. The included recipe works with `scripts/paper.py`. The gallery’s data examples use simulated records, and the library contains named, editable drawings. Each portable project has the selected width. Build it unchanged once, then edit a copy. For project-wide changes see [manuscript styles](manuscripts.md).

## Replace the example

1. Run `python "$S/scripts/paper.py" init my-study --family paired`. See [Manuscripts](manuscripts.md) for the multi-figure version. Open `my-study/paired.csv` and `paired.json` together.
2. Replace the entire table with the study table, or map headers by name. Keep the original source immutable. Explain any filtering, join, conversion or summary. Keep IDs as strings. Confirm the unit of replication and missing-value convention.
3. Review every option. Delete example-specific claims, palette roles, limits, labels, sample sizes, independence assumptions and hypothetical mechanisms that do not apply. Edit `style.json` too if using the paper builder. Set `simulated` to `false` only for verified study inputs. A new data file passed to `figures.py` uses no bundled settings.
4. Render, inspect and revise. Supply `--style my-study/style.json` if the project has a shared registry. Use the CLI to make the proof the user needs. Deliver a script or command that runs with their files.

```sh
python "$S/scripts/figures.py" paired --data my-study/paired.csv \
  --settings my-study/paired.json --journal nature --width-mm 89 --out revision-1
```

UTF-8 CSV and tab-delimited `.tsv` files use one header row. Extra columns stay in the original file. Map the required columns in settings. Retain any additional fields that change the interpretation in the script and explanation. Blank and `NA` denote missing quantitative values where supported. Zero stays zero. Duplicate keys, non-finite values, clipped ranges and unknown options stop the build. Do not invent replacement data or silently accept a dropped row. The renderer checks for whole copies of the demonstration rows even after sorting or header mapping, and for a copy of the calibration image with identical pixels. Partial copies or edited simulations can escape these checks. Confirm actual provenance before changing the simulation status.

For a table with `plant,visit,leaf,width_mm` use a settings file like this. Condition order always matters.

```json
{
  "columns": {"unit":"plant","condition":"visit","id":"leaf","value":"width_mm"},
  "options": {"conditions":["early","late"],"unit_name":"Plant","measure":"span",
              "label":"Leaf span","unit":"mm","interval":"none"},
  "simulated":true
}
```

In R the bridge calls the identical renderer. No special R packages are needed for the bridge. Use the native R starters for an R-only analysis. Keep the table beside its source image for spatial work. Use `FIGURE_PYTHON` to specify a different Python executable.

```r
source(file.path(S, "scripts", "figures.R"))
scientific_figure("paired", "r-proof", data = my_table,
                  settings = "my-study/paired.json", journal = "nature", width_mm = 89)
```

## Choose by scientific question

Only load the relevant pair of files in [inputs](../templates/plates/inputs/). Each recipe describes a data contract, not the limits of the skill. Adapt the drawing and the evidence checks if the study’s biology differs.

### Comparative phylogenomics

- **Quartets** · [table](../templates/plates/inputs/quartet.csv) · [settings](../templates/plates/inputs/quartet.json). `id,sites,split`, one resolved tree per unique ID. `sites` is positive integer alignment length. `taxa` gives four distinct uppercase codes in display order. Each split such as `IJ|KL` uses every code once. Reversing either pair or swapping halves is equivalent. Set `methods` only for independently established results. The other topology can still occur. The example uses 50 published **simulation** files in this repository. Each resolved tree contributes one vote. Give unresolved and omitted trees separately. No inference of support or of the species tree follows from these counts.
- `bin_width` groups integer lengths from the displayed lower endpoint, including that endpoint. Preserve exact lengths in `identities.csv`. `id_prefix` removes a common prefix for display only. When IDs would collide or overflow, read the numbered key in that file. At full width lengths run down rows. In a column they run across the top. Trace a gene and check the topology itself.
- **Traits** · [table](../templates/plates/inputs/traits.csv) · [settings](../templates/plates/inputs/traits.json). `node,parent,value,features` defines a rooted topology, one root with blank parent and unique node keys. Leave internal data empty. Each tip has one value or `NA` and one positional `0`, `1` or `?` per named character. Preserve leading zeroes. Unknowns leave that character’s denominator. `order` can rotate compatible subtrees. Branch lengths in this starter carry no quantitative meaning.

### Genomic architecture

- **Genome** · [table](../templates/plates/inputs/genome.csv) · [settings](../templates/plates/inputs/genome.json). `kind,track,id,start,end,strand,role,value`, unique ID within track. Name `role` using the paper palette. Use a single coordinate convention. Intervals are zero-based and include the start and exclude the end. Convert one-based inclusive `[a,b]` to `[a−1,b)` upstream. Declare the reference assembly, orientation, and original convention.
- `gene` and `segment` use `+`, `-` or `.`. `exon` is unstranded here and uses `.`. Leave values blank for intervals. `point` uses start as its coordinate, blank end and strand, and one value or `NA`. `order` lists each genomic track. `window` must encompass the supplied records. `highlight` is an optional interval. Label `axis` with the actual coordinate and unit. Align only legitimately comparable coordinates. Adjacent equal-kind maps with `link_genes:true` connect matching IDs as undirected block correspondences. Check each link upstream. Orientation arrows carry the strand.
- For `domain` records see the [protein table](../templates/plates/inputs/protein.csv) and [settings](../templates/plates/inputs/protein.json). Supply both with the `genome` command. Each `protein_lengths` key identifies one protein track. Use half-open amino-acid boundaries, strand `.` and blank value. The protein panel uses its own shared ruler. Base coordinates have no automatic correspondence to these domains.

### Nested observations and paired changes

**Paired** · [table](../templates/plates/inputs/paired.csv) · [settings](../templates/plates/inputs/paired.json). `unit,condition,id,value`. A row represents one subordinate observation within one unit and condition. Specify `conditions` as [reference, comparison]. IDs must be unique in each unit-condition cell. Reusing an ID across conditions does not create a subordinate pairing. Condition means use all observed subunits. Difference means comparison minus reference. The final estimate weights each complete unit equally. Counts follow the key order. Keep incomplete units in the display and inspect `units.csv`.

`interval:"none"` is descriptive. A percentile bootstrap resamples complete unit changes with replacement 10,000 times only with `interval:"bootstrap"` and `independent_units:true`. Record the seed (default 21). Do not assume independent subunits. With few units, dependence, informative missingness, crossed effects or a different estimand, use a justified study-specific analysis and extend the plot. State the uncertainty limitations.

### A proposed mechanism and a discriminating observation

**Mechanism** · [table](../templates/plates/inputs/mechanism.csv) · [settings](../templates/plates/inputs/mechanism.json). `state,id,value,prediction_a,prediction_b`, unique observation within state. Repeat each model’s fixed numeric prediction consistently within state. Name the models in order. `states` maps each state to a drawing. The surface-complex vocabulary is `empty`, `free`, `docked`, `blocked` or `proposal`. Use it only for a compatible biological question. Change the illustration and captions together for other systems. If provided, `control` must match a state. The free-text `interpretation` explains the hypotheses, not a conclusion. Supply justified `limits`, including all observations and both predictions. Compare [three compositions](art-direction.md). Predictions are inputs, never fitted silently from the measurements.

### Calibrated fields and regions

**Spatial** · [table](../templates/plates/inputs/spatial.csv) · [settings](../templates/plates/inputs/spatial.json). `id,x_px,y_px,value`. The demo generates a synthetic numerical calibration target and can be materialized with `paper.py init fields --family spatial`. Never substitute it for an acquisition.

- Use a local single-frame opaque upright 8-bit grayscale PNG or TIFF. Preserve acquisition originals, bit depth, raw metadata and calibration records separately. Adapt the reader for higher bit depths or other channels. Do not down-convert originals to satisfy this example. Image editing and reconstruction are outside this renderer.
- `image` is relative to the table’s folder. Specify `pixel_size` in x,y order, `length_unit`, `bar` lengths in full-field and detail order, `selection` rationale and `processing` history. The origin is at the upper left. Center indices are zero-based integers. The center of pixel (i,j) is at (i+0.5,j+0.5) in edge coordinates. `detail` gives left, top, right, bottom edges, excluding the last two. The displayed aspect uses physical pitch in both directions. Horizontal bars use the x pitch.
- `roi_side_px` is the odd pixel width of a centered square region. `mode:"roi_mean"` requires an empty value column. It reads original digital numbers directly. `mode:"provided"` uses the supplied values. State the external method and units. Both keep the region bounds. Each numbered region must fall inside the crop. Inspect clipping, region selection, comparability and any shared source of dependence. Keep overlay boxes clear of critical evidence and supply unannotated originals through an appropriate channel.
- Check `regions.csv`, `calibration.csv` and `preflight.json`. The renderer compares the RGB pixels of the embedded images with the original matrix and literal crop. Calibration truth, acquisition integrity and appropriate biological sampling still require review.

### Time and development

**Time** · [table](../templates/plates/inputs/time.csv) · [settings](../templates/plates/inputs/time.json). `id,time,value`, one observation per individual and numeric elapsed time. Supply `time_unit`. By default all individuals share the union of observed times. Provide `schedule` for visits missing across the entire cohort. `max_gap` breaks long connections. Lines only join adjacent available visits within this threshold. A blank, `NA` or absent visit breaks the line. Crosses occupy the center of the row and carry no y value. Check `gaps.csv` when present and `times.csv` for changing denominators. An available-case median can change with membership. For staggered enrollment model eligibility explicitly.

Optional `stages` use time and label. Omit the drawing for text events or use `bud`, `opening` and `expanded` for schematic context. Use another drawing for other developmental systems. Do not infer a specimen’s actual stage from its time.

### A distribution or a drawing alone

**Distribution** takes `group,id,value`. Set `groups` to control order. Give `measure`, `label`, `unit` and optionally `palette`. Width and height adapt to label metrics and point occupancy. Overfull exact ties may use a multiplier with every member ID in `marks.json`. For an unworkable density, split or provide an overview and a keyed detail. **Library** takes no table. See [drawing components](drawing-components.md).

## Interpret outputs

- `figure.pdf` is the print proof. `figure.svg` preserves text, grouped components and observation IDs. `figure.png` is for viewing. `figure.caption.txt` and `figure.alt.txt` are drafts. Revise both against the source and the article. Replace placeholder units. Preserve specialist typography, including italics and case-sensitive symbols.
- `records.csv` retains the mapped input fields. `marks.json` records mark references in mm from the upper left. A mark can represent one value, several exact ties, an interval or a computed quantity. `art.json` describes named component landmarks when present. Some rows have an explicit missing-value mark, others contribute to denominators or metadata only.
- `manifest.json` records the effective settings, source and output hashes, library versions, palette choices and outstanding checks. Keep normalized tables and ID keys private when necessary. Hashes detect changes relative to a trusted build. They do not prove source accuracy.
- `preflight.json` distinguishes fixes from review notes. Inspect the PDF independently. The command returns 0 when no automatic fixes are flagged, 1 on proof issues and 2 on invalid CLI input. If evidence cannot fit, correct the layout, split tracks on common scales or change placement. Preserve every record and the full study range.
