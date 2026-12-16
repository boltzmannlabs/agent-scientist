# Figure reference

`scripts/figures/figure.mjs` draws saved SpecDeck views as print-ready SVG for the template. It supports line, stick
and contour views: 1D NMR, IR, UV–vis, chromatograms, mass spectra, and HSQC, HMBC, COSY and NOESY. Heatmap and image
views are not drawn; copy image assets instead.

```sh
sh <plugin>/scripts/pdf figures views export          # id, kind, series, axes and title of each plottable view
sh <plugin>/scripts/pdf figures figures.json          # render every figure into figs/
sh <plugin>/scripts/pdf figures figures.json protons  # render one figure
```

## figures.json

```json
{
  "export": "export",
  "out": "figs",
  "figures": [
    {"name": "carbon", "size": "column", "height": 50,
     "panels": [{"view": "carbon-comparison"}]},
    {"name": "protons", "size": "full", "height": 66, "legend": "shared",
     "panels": [{"view": "proton-comparison", "x": [6.5, 10.1], "title": "Downfield and aromatic regions", "share": 0.7},
                {"view": "proton-comparison", "x": [4.05, 4.95], "title": "OCH₂ region", "share": 0.3}]}
  ]
}
```

Paths are relative to `figures.json`. `export` is the SpecDeck report export folder, which contains `report.json`.

### Figure fields

| Field | Meaning | Default |
| --- | --- | --- |
| `name` | output file `figs/<name>.svg` | required |
| `size` | `column` (90.5 mm, one column) or `full` (187 mm, both columns) | `column` |
| `height` | height of each panel in mm: frame plus x axis, excluding the title and legend above | 50 column, 58 full |
| `layout` | `row` (panels side by side) or `column` (stacked) | `row` |
| `legend` | `inside` (each panel, top right), `panel` (above each panel), `shared` (above all panels, from the first panel), or `none` | `inside` |
| `titles` | `above`, `letters` (a, b, … and the title), `inside` the frame, or `none` | `above` for one panel, `letters` for several |

### Panel fields

| Field | Meaning |
| --- | --- |
| `view` | view id or exact title, from `figure.mjs views` |
| `title` | panel title; defaults to the view's title; `""` for none |
| `x`, `y` | display window in axis units, in either order (`[9, 2.8]` or `[2.8, 9]`); defaults to the view's saved window, or the full data range when it has none |
| `datasets` | dataset ids to show, in this order; defaults to all the view's series |
| `series` | replacement series list, `[{"dataset_id": ..., "label": ...}]`, for relabelled subsets |
| `normalize`, `offset` | display scaling: divide each trace by its largest absolute value in `normalize` `[from, to]`, then stack the traces `offset` apart; state this in the caption |
| `xlabel`, `ylabel` | axis title replacing the dataset's, e.g. `"m/z"` where the data says `m/z (m/z)`; keep the meaning and units |
| `grid_lines` | Show plot grid lines. Defaults to `false`; axis labels and the frame remain visible. PDF figures only. |
| `observations` | `true` shows all view observations; `false` hides them; an array of observation IDs shows only those records. Defaults to `true` for line/stick plots and `false` for contours. Selection changes PDF figures only. |
| `integrals` | `true` shows saved integral curves; default `false`. Requires observations not explicitly disabled. |
| `labels` | Assignment label objects; see below. |
| `contour_scale` | multiplies the contour levels; 0.5 to 0.8 shows weaker cross-peaks, and lower values show noise |
| `share` | relative width in a row (default 1) |
| `height` | this panel's height in mm, overriding the figure's |
| `export` | a different export folder for this panel |

## Sizes and choices

- **Windows.** Axis directions follow SpecDeck: ppm and wavenumber run high to low, and the y axis includes zero. A view
  with no saved window shows the full data range, often with wide empty margins (¹H from −4 to 16 ppm), so set `x`.
- **Preview.** `build.py figs/name.svg` writes `figs/name.png` at the printed size.
- **Common heights.** At column width, use panel heights of 50 mm for ¹H/¹³C overviews, 36 mm for 1D expansions, 50 mm for paired regional 2D panels, 40 mm for chromatograms, and 36 mm per mass-spectrum panel. Height includes the frame and x axis, excluding titles and legends. Keep comparable figures consistent; override only for readability. Never enlarge figures to fill a gap.
- **2D at full width.** A single 2D panel at full width is mostly empty space; pair it with another panel instead.
- **Rows of panels.** Three panels across the full width (59 mm each) work for spectra with few labels.
- **Long legends.** Many long series labels make a tall legend. Prefer a shared legend, or fewer traces per panel.
- **Fixed print style.** Text is 6.5 pt, titles 7 pt, traces 0.6 pt and contours 0.45 pt; diamonds are 4.8 pt tip to tip (2.4 pt half-diagonal in the manifest). These are
  the same in every figure. Tick labels that SpecDeck would write as `1.5e+7` print as `1.5`, with `×10⁷` in the axis
  title.

`figs/figures.manifest.json` records each figure's views, windows, datasets and display scaling, for the report's
provenance.

## Assignment labels

Add `labels` to a panel. For 1D plots, the exporter places the label above the trace near `x`; for 2D plots, supply both `x` and `y` in dataset axis units.

```json
{"view":"protons","labels":[{"x":4.12,"text":"H-2"},{"x":2.50,"text":"DMSO","color":"grey"}]}
```

```json
{"view":"hmbc","labels":[{"x":4.12,"y":168.3,"text":"H-2/C-7","offset_mm":[2,-2],"leader":true}]}
```

Each label accepts `x`, `y` (2D only), `text`, `dataset_id`, `color` (`teal`, `grey`, or `#RRGGBB`), `offset_mm` and `leader`. Specify `dataset_id` for overlays. Offsets move right/down at printed size; negative values move left/up. Labels use title teal and Inter Semibold. 1D labels stay above their signal or diamond without a leader unless displacement makes the association unclear. Prefer vertical alignment; set `leader` explicitly when needed. Clipped peaks use the visible frame for label placement. Automatic placement lifts overlapping labels; explicit offsets take precedence. Warnings identify edge or label collisions for visual refinement. Out-of-window labels are omitted with a warning. Settings and resulting positions are recorded in the figure manifest.

Inside legends retain the saved trace colours and line styles. Inspect for obscured peaks; choose `legend: "panel"` or `"shared"` when necessary. A legend too large for the frame produces an error rather than being clipped.
