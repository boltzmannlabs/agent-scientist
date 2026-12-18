# Data scene pack (`line`, `dot`, `scatter`, `matrix`)

Shot kinds that plot a run's own result files. Every number on screen — points, tick labels,
end labels, best values, matrix marks — is read from a result CSV through the claims ledger;
nothing on a data chart is typed by hand.

- Python half: `scenes/data.py` (installed as `skill/scripts/scenes/data.py`, `KINDS` at the top)
- Page half: `scenes/data.js` (installed as `skill/stage/scenes/data.js`, loaded by `stage.mjs`
  after `stage.js`; registers `window.SciStage.scenes.line|dot|scatter|matrix`)

Files in this folder:

- `skill/` — the working copy of the research-explainer skill with the pack installed
- `lab-a/`, `lab-b/` — the two test storyboards (line+scatter, dot+matrix) with CSVs and speech
- `negative/` — the wrong storyboards the gate rejects (see `NEGATIVE.md`)

Note: `skill/stage/stage.js` carries a two-line fix that was missing upstream (the `stage.util`
assignment ran before its helpers were defined, a TDZ error that killed every page load, and
`window.SciStage` did not expose `scenes`). Upstream has the same fix now.

## The chart spec (inline in the shot)

The chart lives in the shot; give it an `"id"` to keep one layer across shots (the first shot
that shows an id defines it; the layer key is `data:<id>`, else `data:<shot id>`).

### line — traces over an x axis, drawn as the narration speaks

```json
{"kind": "line", "chart": {
  "id": "search",
  "x": {"column": "candidates", "label": "candidates examined", "log": true},
  "y": {"column": "verified", "label": "verified connections", "log": true},
  "series": [{"claim": "graph", "name": "compositional graph", "colour": "teal"},
             {"claim": "baseline", "name": "connectivity alone", "colour": "grey"}],
  "ends": true,
  "note": "optional footnote", "title": "optional, rarely"}}
```

- `x`/`y`: `column` (required), `label` (defaults to the column name), `log` (optional).
- `series`: each names a ledger `claim` (below); `name` defaults to the claim's label, `colour`
  to a quiet rotation through the palette.
- `ends: true` puts a small value label at the last point of each trace, read from the file.
- Points are the rows selected by the claim's `where`, sorted by x; at least two per trace.

### dot — samples or poses as dots on one axis, one lane per group

```json
{"kind": "dot", "chart": {
  "id": "poses",
  "axis": {"column": "score", "label": "docking score"},
  "best": "min",
  "groups": [{"claim": "aspirin_poses", "name": "aspirin", "colour": "teal"},
             {"claim": "paracetamol_poses", "name": "paracetamol", "colour": "gold"}]}}
```

- Long-format CSV (e.g. `ligand,pose,score`): the claim's `where` picks a group's rows, the
  `axis` column gives each dot. `best` is `"min"` (default) or `"max"`; the best dot of each
  group is ringed and labelled with its value, read from the file.

### scatter — predicted against true, with the identity line

```json
{"kind": "scatter", "chart": {
  "id": "docking",
  "x": {"column": "true", "label": "measured affinity"},
  "y": {"column": "predicted", "label": "predicted affinity"},
  "series": [{"claim": "pose", "name": "pose predictions", "colour": "teal"}],
  "identity": true, "note": "affinity, kcal per mole"}}
```

- Same axis and series shape as `line`, minus `ends`. `identity: true` draws the dashed line
  where predicted equals measured. Points pop in sequence once the series is cued.

### matrix — rows against columns with marks

```json
{"kind": "matrix", "chart": {
  "id": "contacts",
  "rows": {"column": "ligand", "label": "ligand"},
  "columns": {"column": "residue", "label": "residue"},
  "value": {"column": "contact"},
  "scale": "boolean",
  "series": [{"claim": "contacts", "name": "contacts", "colour": "teal"}],
  "note": "one mark per residue contact"}}
```

- Exactly one series. The grid's row and column names are the distinct values of the two
  columns among the selected rows, in file order (so a ligand with no contacts does not appear);
  every selected row is one mark at (row, column). `scale` is `"boolean"` (default; a mark
  where the value is positive) or `"number"` (mark strength follows |value|). Either side is
  capped at 24 names. Marks sweep in one after another on the series' cue.

## The claim behind a series

```json
{"id": "graph", "label": "verified connections found by the compositional graph", "value": 9,
 "source_file": "search.csv", "locator": "csv:rows:method=graph", "epistemic_status": "observed",
 "series": {"where": {"method": "graph"}}}
```

- `source_file` sits beside the storyboard. `where` maps column → exact cell value; the pack
  plots the rows where every entry matches. Keep `locator` consistent with `where` (here
  `csv:rows:method=graph`), so the ledger's own verification agrees with the drawn picture.
- `value` must equal the number of rows `where` selects — the gate checks this against the file.
- The file must hold every column the chart names (axis columns and `where` keys), the needed
  cells must parse as numbers, and a log axis cannot hold values ≤ 0.

## Cues

A series rises on its word when the beat carries a cue that names it — `target` may be the
series `name`, its `claim` id, or its index (`"0"`, `"B1.1/0"`), action `"show"` or `"count"`
(a count cue also gets the sound tick); `at: "end"` is honoured. Otherwise series stagger in
from the shot start (0.45 s apart, like the built-in chart's bars). A series whose cue belongs
to a later beat stays hidden in earlier ones. The gate also rejects a show/count cue whose
target nothing in its beat can show. Per-kind arrival windows: line 1.6 s, scatter 1.3 s,
dot 0.9 s, matrix 1.2 s. Legend labels (`line`, `scatter` only) are DOM elements carrying the
series' `data-cue`, so the core's rise-in runs in step with the drawn trace.

## Palette

`teal #3ad6a3 · gold #e8c34e · ice #56b4e9 · violet #a48ae0 · grey #98a4b3 · rose #e77a97`.
Any other name is rejected. Labels are 20–24 px, ticks 21 px, one or two faint gridlines,
no chart title unless `title` is given. Canvas 2D at 2× (3088×1220) inside the `full` slot
(1544×610); `snapshot(live)` returns a drawn copy so dissolves keep the picture. Beats with a
data shot must keep the top layout.

## Gate rejections (`check`)

Missing chart object; a series claim that is not in the ledger; the same claim twice in one
chart; a claim without `series.where`; a `where` that selects nothing or a `value` that is not
exactly the selected row count; columns absent from the file; cells that do not parse as
numbers; a log axis fed zero or negative values; an unknown colour; a trace with fewer than
two points; `best` not min/max; a matrix scale that is not boolean/number, more than one
series, or a side over 24; names/labels over 6 words; notes/titles over 12 words or carrying a
number that is not in the ledger; `layout: "lower"`; and any show/count cue the beat cannot
honour. See `NEGATIVE.md` for the verified messages.
