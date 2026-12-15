# SpecDeck report schema

Use this reference when authoring custom arrays or view settings. The package is UTF-8 JSON; opening and updates validate it automatically.

Report-level `created_at` and `updated_at` are runtime-managed UTC timestamps. Creation sets both; saved content changes update only `updated_at`. Reads and unchanged saves preserve them. Omit them when authoring; returned null dates are unknown.

Omit `format` and `schema_version` when authoring a new report, inline or as a JSON file; SpecDeck supplies them. Preserve these fields when importing or editing an exported report. Saved and exported reports always include both fields; incompatible supplied versions are rejected. The saved-data version is independent of the SpecDeck software release.

## Minimal signed trace

```json
{
  "id": "my-report",
  "title": "My experimental data",
  "sources": [{"id": "original", "details": {"path": "/absolute/path/to/original.csv", "sha256": "actual-file-sha256-here"}}],
  "datasets": [{
    "id": "trace-a", "kind": "trace", "source_ids": ["original"],
    "axes": {"x": {"label": "Wavenumber", "unit": "cm⁻¹", "quantity": "ir_wavenumber"}, "y": {"label": "Intensity", "unit": null}},
    "data": {"x": [4000, 3000, 2000, 1000], "y": [0.1, 0.5, -0.1, 0.2]},
    "details": {"processing": {"description": "Decoded source columns without smoothing or normalization"}}
  }],
  "views": [{
    "id": "infrared", "title": "IR — sample A", "kind": "line",
    "series": [{"dataset_id": "trace-a"}]
  }]
}
```

Use actual source paths and checksums, not the illustrative checksum above. The viewer does not open those original files. For generated data use `sources: []`, `source_ids: []`, and explicitly identify the data as synthetic in `details.processing`.

## Numerical arrays

`trace`: equal-length `data.x`/`data.y`; arbitrary coordinate order, including repeats, is preserved. Trace y permits `null` gaps (inline or through a retained null mask); all other values must be finite.

`grid` datasets have `data.x`, `data.y`, and flattened `data.z`. Grid axes must each contain at least two strictly monotonic coordinates. `z[j * x.length + i]` is the signal at `(x[i], y[j])`; this remains true for descending axes. Provide labels and units for x, y and z.

Any array can instead be a file descriptor:

```json
{"file": "arrays/signal.f64", "dtype": "float64-le", "length": 32768, "sha256": "actual-sha256"}
```

Supported binary types are little-endian float64 and float32 (`float64-le`, `float32-le`). Files must be inside the package directory, with exact byte lengths. The checksum is optional but verified when present. Trace y binary files may include `nulls: {file, sha256?}`. The mask uses one bit per sample, least-significant bit first; 1 means missing. Its length is `ceil(length/8)` bytes, with unused bits zero. Numerical files remain finite. Export preserves numerical bytes, dtype and mask bytes. Large arrays should use files to keep authoring manageable. Ship the JSON and its array files together.

Use `inspect_dataset` to read retained trace or grid values. Optional `bounds` selects exact samples in dataset coordinates, preserving order and missing values. Small selections return inline; set `output_dir` for a new directory containing a metadata manifest and binary arrays. Full-array file output preserves stored dtype and bytes. Use the returned revision for subsequent edits.

## Scientific text fields

Records accept only declared fields. Put additional supporting metadata in `details`.

Record IDs use ASCII letters, digits, underscore, dot or hyphen; `.` and `..` alone are invalid.

Reports, molecules, views and observations use `title` for the name or headline, `summary` for the brief finding or key measurements, and `explanation` for fuller interpretation and caveats. Their existing field requirements and limits are described below and in the molecule and observation references.

Reports, sources, datasets, molecules, views, observations, entities, assignment alternatives and assets accept optional `context` (background for future analysis) and `details` (freeform JSON metadata). Neither is displayed. Axis, legend, column, atom-group and entity labels retain `label`; scheme text and captions retain their own fields.

Report `summary` and `explanation` communicate the overall findings and interpretation for reading on demand. Synthesize across experiments; keep experiment-specific reasoning on the relevant views and observations. Both are optional, with limits of 2,000 and 20,000 characters respectively.

Edit report-level fields with `update_records`, using an entry such as `{"target":{"section":"report"},"set":{"summary":"Overall finding"}}` in `updates`.

## Views

Optional `summary` (up to 2,000 characters) gives a short scientific takeaway; `explanation` (up to 20,000 characters) gives interpretation, reasoning or caveats. Both are shown in a card opened from the information button in the bottom evidence panel when nothing is selected. The view `title` is its heading. `context` retains background for agents; `details` stores freeform supporting metadata. These fields apply to every view kind.

Views appear in package order with the supplied `title`. Titles may contain Unicode and need not be unique; filenames belong in source metadata.

- `line`: continuous traces.
- `sticks`: discrete centroid mass spectra.
- `contour`: a 2D grid.
- `heatmap`: a 2D grid with a signed colour map.

`group_path: ["Small molecules", "Compound 8"]` lists outermost group first: at most 8 trimmed, nonblank labels, each ≤120 characters. Tabs appear only in their group; omitted/empty paths appear under Overview in grouped reports. Grouping affects navigation only across all view kinds. Group names are free text. Groups follow first appearance; tabs retain `views` order. `view_order` must list every resulting view ID exactly once. Parent groups may contain views and subgroups. Set/unset `group_path` with `update_records`; overview reads include paths.

Spectrum views use `series: [{dataset_id, label?, style?, display?}]`; `label` names the legend entry. Line/stick overlays require matching units; otherwise separate views or explicitly convert and document values. Contour and heatmap views require exactly one series entry: `series: [{"dataset_id":"grid-id"}]`.

Stack line/stick series with `display: {y_scale, y_offset}`: displayed y = source y × scale + offset; defaults 1, 0. Scale must be positive and finite, offset finite. Requires linear y and each dataset once. Reuse original datasets/annotations: coordinates, measurements and evidence stay in source units. No automatic normalization.

Spectrum, image and table views accept `observation_ids`; spectral observations may include integrals. IDs must belong to the view’s data. Evidence remains accessible; selecting an omitted observation temporarily reveals it.

`x.range`/`y.range`: finite increasing `[low, high]` in displayed units before logarithms, independent of direction. Sets initial/Reset framing without changing datasets or annotations; overrides padding and `include_zero`. Omit for full-data scaling. Must overlap displayed data; log bounds must be positive. Panning and evidence navigation retain the full data extent.

`x`/`y`: `direction: "ascending" | "descending"`, `scale: "linear" | "log"` (default linear). Ascending x runs rightwards, y upwards. Log axes require positive data. `y.show_ticks` controls numerical y labels; defaults on for grids and traces with known y units. Axis `include_zero` includes zero in the full window; defaults true only for linear trace y, forbidden on log axes. Negative signals are preserved; +/- changes display only.

`navigation: "x" | "xy"` controls zoom/pan/focus; defaults: trace `x`, grid `xy`. Use `xy` for parametric traces such as CV or Nyquist plots.

Contour `contour_levels: [values...]` uses dataset z units: finite positive, negative or zero levels, drawn as supplied without normalization or a mandated threshold estimator. Default geometric levels start at 12% of maximum absolute signal; +/- scales display levels. Heatmaps use signed square-root colour scaling and the strongest absolute sample per screen pixel—display approximations, not transformed measurements.

### Plot styling

View styling leaves measurements/evidence unchanged; omitted fields use defaults.

- Line/stick `palette`: `specdeck` (default), `monochrome`, `plasma`. SpecDeck starts black/teal; colours cycle with solid lines. Monochrome cycles patterns.
- Series `style: {color: "#RRGGBB", line_style, line_width}`. Patterns: `solid`, `dashed`, `dotted`, `dash-dot`, `long-dash`, `dash-dot-dot`; width >0 and ≤10 CSS pixels.
- `contour_style: {positive: {color, line_style, line_width}, negative: {color, line_style, line_width}}` overrides each sign independently; defaults solid black positive/red negative.
- Heatmap `color_scale`: `teal`, `rose-teal`, `purple-green`, `plasma`, or 2–32 `#RRGGBB` stops spanning the full scale. Defaults: teal for nonnegative data, rose–white–teal for signed data. Signed ranges are symmetric about zero at the midpoint; named diverging scales use their positive half for nonnegative data. Plasma has no neutral white zero.

Apply Plasma through the view fields (for contours, explicit purple/orange sign colours). Annotation classification and molecular element colours are independent.

Example series: `{"dataset_id":"measured","label":"Measured","style":{"color":"#0f766e","line_style":"solid"}}`.

### Axis conventions and verification

Declare a known physical quantity in each dataset axis, for example:

```json
"axes": {
  "x": {"label": "F2, 1H", "unit": "ppm", "quantity": "nmr_chemical_shift"},
  "y": {"label": "F1, 1H", "unit": "ppm", "quantity": "nmr_chemical_shift"},
  "z": {"label": "Intensity", "unit": null}
}
```

Axis `quantity` sets default direction; explicit view `direction` overrides it. Tab names do not affect defaults.

| Axis meaning | Default direction | Expected display |
| --- | --- | --- |
| `nmr_chemical_shift` | descending | High shift at left on x, at bottom on y |
| `ir_wavenumber` | descending | High wavenumber at left on the usual x axis |
| Other or unspecified quantity | ascending | x increases rightwards, y increases upwards |

`quantity` is an optional open string; unknown values are allowed. Units do not identify meaning (ppm may be concentration; Hz may be coupling or frequency). Declare known quantities; specify other direction conventions explicitly. Overlays with conflicting inferred directions require an explicit direction or separate views. `inspect_report` returns resolved x/y settings.

- **2D NMR:** map direct F2 to x and indirect F1 to y when using the usual layout. J-resolved ppm/Hz maps reverse the shift axis only by default; describe the J-axis sign convention separately.
- **IR:** wavenumber descends; absorbance or transmittance increases upwards. Absorption bands may point up or down depending on the measured signal; do not invert intensities to make the trace resemble another convention. IR wavelength, UV/Vis and CD wavelength normally increase to the right.
- **Mass spectra/chromatograms:** m/z or retention time increases to the right; intensity upwards. FID time increases to the right. Impedance uses the labelled imaginary-component sign without silently negating it again.

## Image views

Store original image paths, PDF page numbers and conversion notes in `asset.details.provenance`.

Image views use `kind: "image"`, `asset_id` and `alt`. See [preparation](preparation.md) for image/PDF inputs and [observations](observations.md#anchors) for image annotations.

## Tables

Use tables for concise, discrete experimental results that a chemist can interpret directly.

Never dump raw records, exhaustive feature catalogues or processing diagnostics into the viewer. Do not work around table limits by splitting a collection across multiple tables or tabs, or create tabulated copies of plotted measurements solely for evidence linking. This applies regardless of the requested depth of analysis. Keep the underlying data available for inspection and present findings that a chemist can meaningfully review.

Annotate spectra and other plotted measurements directly; do not create tables summarising their features unless the user explicitly requests a table. Example fragment (illustrative values):

```json
{
  "datasets": [
    {
      "id": "results",
      "kind": "table",
      "source_ids": [],
      "columns": [
        {
          "id": "found",
          "label": "Found",
          "type": "number",
          "unit": "%"
        }
      ],
      "data": {
        "rows": [
          {
            "id": "C",
            "values": {
              "found": 48.20
            }
          }
        ]
      }
    }
  ],
  "views": [
    {
      "id": "composition",
      "kind": "table",
      "title": "Elemental analysis",
      "dataset_id": "results"
    }
  ]
}
```

Columns use `number`, `text` or `boolean`; supply every cell, using `null` for missing values. Put provenance/transformations in `details` and actual sources in `source_ids`. Tables have no axes or spectral processing fields. Retain row/column IDs when reordering. Replace data through `write_datasets`; retrieve values with `inspect_table`.

Tables allow at most 20 columns, 100 rows and 500 characters per text cell. Table views use `title` for the tab name and optionally `molecule_ids` to select the molecules displayed alongside the table.

Observation anchor: `{"kind":"table","dataset_id":"results","areas":[{"row_ids":["C"],"column_ids":["found"]}]}`. Each area selects the row/column intersection; separate areas preserve disjoint cells. `"all"` selects a whole dimension, including future additions. Existing entity/target links and observation cards apply; omit axis-specific links, marker placement and integrals.

## Retained data

Numerical arrays and images are retained in a shared local store. Reuse references returned by inspection within the same library; use export_report to create a self-contained portable package. Moving reports to Trash preserves their data. Permanent deletion removes only data no longer needed by any retained report.

Dataset inspection includes `data_ref`, which can be used as the dataset `data` in an import or update. Each array reference is `{blob: "sha256:<hash>", dtype: "float64-le" | "float32-le", length: number, nulls?: "sha256:<mask-hash>"}`. Image assets may use `blob` instead of `file` or `data`. References identify retained bytes, not scientific entities; preserve dataset IDs and provenance independently.

When importing a report from `package_path`, image files must resolve inside the folder containing the report JSON. Inline authoring may reference explicitly selected external image files; SpecDeck retains their contents automatically.
