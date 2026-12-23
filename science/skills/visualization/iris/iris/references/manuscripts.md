# A visual system for the whole paper

Use this workflow for a set of figures, a supplement, a revision that changes shared semantics, or a request to harmonize an existing manuscript. For a single straightforward chart, one settings file is usually enough.

For a main figure with several illustrated cases and a linked supplement, see [Illustrated research figures](illustrated-series.md). It includes a complete pair built from the same specimens and checks that read both exports.

## Start a project

Use the [renderer environment](figure-starters.md). The default starter includes three independent simulated examples with a shared leaf-span display. No cross-study inference or record linkage is implied.

```sh
python "$S/scripts/paper.py" init my-paper
python "$S/scripts/paper.py" build my-paper/paper.json --out review-1
python "$S/scripts/paper.py" audit review-1 --project my-paper/paper.json
```

Open `review-1/index.html` in a browser. The page works locally and downloads files from the associated proof folders. Select a measurement, follow the ring and check the contributing rows. The ring marks an anchor and is absent from the publication files. Check final dimensions in the PDF. CSS print units on a display do not guarantee a physical scale.

To choose a smaller set of editable files, repeat `--family` after `init`. For instance, `init genetics --family genome --family quartet`. Use the original CSV headers or an explicit mapping. Retain the JSON settings in version control, together with a documented link to each original source.

## Specify the agreement

Make a table of recurring entities, measured quantities, terms and artwork before laying out the paper. Give each a stable key. Use the same term, capitalization, palette slot, outline, order and units in all appearances of an entity. Separate the key for a level from that of a change, ratio, prediction or transformed quantity. Custom figures can draw from this file and record the same decisions in their legends.

```json
{
  "terms": {"early":"Early", "late":"Late"},
  "roles": {
    "early":{"palette":"contrast_three","index":1,"symbol":"circle"},
    "late":{"palette":"contrast_three","index":2,"symbol":"triangle"}
  },
  "measures": {
    "span":{"label":"Leaf span","unit":"mm","limits":[6,24]},
    "span_change":{"label":"Change","unit":"mm","limits":[-2,6]}
  }
}
```

- Indexing starts at 1 in the retained ggpubfigs/pypubfigs palettes and in the two local palettes defined by the [renderer](../templates/plates/color_metrics.py). Roles can also specify a display `label`. Built-in slots `first`, `second`, `third` and `plant` provide colors for drawings. Give recurring biological entities their own keys. Valid point symbols are `circle`, `triangle`, `square`, `diamond`, `down`, `plus` and `cross`. Fixed shapes, such as prediction diamonds, carry a local meaning. The manifest records actual identity shapes separately from the default palette slots.
- `font` may specify an installed family. The default preference is Arial, Liberation Sans and then DejaVu Sans. Explicit unavailable fonts stop the build. Match the journal’s typography and embed fonts. `panel_case` can be `upper` or `lower` when compatible with the profile. Recheck glyphs and scientific italics in the exported PDF and the recipient’s SVG editor.
- Set `measure` to `span` in each relevant figure’s options. Supply the actual unit in the settings. A label never converts values. Put verified unit conversions in the input-preparation script. Declare shared limits that contain all intended observations. Keep comparable panels on common limits unless a scientifically motivated exception is labeled and explained. Document any distinct measurement key. The builder refuses an inconsistent recurring measure even if the plots separately pass preflight.
- Keep panel order, baseline, stroke family, line meanings and treatment of missing values explicit. Reuse the same [drawing function and landmark names](drawing-components.md) for the same object, including mirrors and insets. Maintain subject-specific topology, provenance and scale. Inspect these manually alongside the program’s checks.

## Describe the build

The recipe names local files relative to its own folder. Each figure gets a unique folder name beginning with a letter. The other allowed characters are letters, digits, underscores and hyphens.

```json
{
  "title":"Leaf span",
  "journal":"nature",
  "style":"style.json",
  "figures":[
    {"id":"fig1-traits","family":"traits","data":"traits.csv","settings":"traits.json","width_mm":183},
    {"id":"fig2-paired","family":"paired","data":"paired.csv","settings":"paired.json","width_mm":89},
    {"id":"fig3-time","family":"time","data":"time.csv","settings":"time.json","width_mm":183}
  ]
}
```

The illustrated mechanism family can also use `design`. The illustration library is the only family without a data table in a manuscript. You can reuse one table and settings file at two widths by naming each placement separately. Use distinct recipes for different journal specifications. A named journal profile is a technical starting point. Check the [current article and artwork policies](journals.md).

## Audit and revise

`paper-lock.json` lists effective terms, measurement scales, fonts, panel conventions, symbol assignments, source-code and package versions, file checksums and every use of each setting. `audit` rechecks the saved gallery, manifests, individual files and recorded agreements. Include `--project` to compare the source recipe, style, table, settings and any primary field file to that build. A missing source or a changed byte requires inspection. Preserve the previous proof, edit the source and build to `review-2`. Use [proof comparison](proof-review.md) for the actual rendered differences.

This is a reproducibility check against a trusted record. It does not authenticate the study, infer biological synonymy, verify a claim in prose or detect a coordinated rewrite of both files and checksums. It cannot ensure that an older hand-drawn illustration matches the new source. Compare a contact sheet of **all** manuscript and supplement panels, including figures outside this builder. Audit direct labels, symbol meanings and linked observations in the final assembled manuscript. Record all justified exceptions.

Keep the review folder private until the project permits sharing. It can contain individual IDs, observations, images, captions and source paths. To submit, select the venue’s requested files and provide de-identified source data through the approved route.
