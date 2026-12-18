# Areas scene pack (`areas.py` + `areas.js`)

Five shot kinds for research areas the protocol-2 pipeline did not serve: `route`, `spectrum`,
`tracks`, `lattice`, `panel`. Together they let a run from any field become a full video.

Files: `scenes/areas.py` (drop into `skill/scripts/scenes/`), `scenes/areas.js` (drop into
`skill/stage/scenes/`). `areas.py` declares `KINDS = ('route', 'spectrum', 'tracks', 'lattice', 'panel')`
and implements `layers(shot, beat, kit, env)` and `check(shot, tag, add, storyboard, claims)` per the
scene-pack contract in `scripts/scenes/__init__.py`; `areas.js` registers
`S.scenes.<kind> = { build(def, key), frame?(live, layer, t) }`. Everything drawn is DOM/SVG, every
animated property is a pure function of `t` (no canvas, so no `snapshot` is needed), labels sit at
22–26 px, thin hairlines carry the structure, and each element rises in on its spoken word and holds.

## Shared rules

- **Every number on screen is either a ledger value or read from the file.** Condition labels,
  captions and titles that contain digits must have those digits as a `show`/`value` form of some
  claim in `claims.json`. Nomenclature locants (`4-methoxybiphenyl`, `2,6-`) and identifier tokens
  (`B2Pin2`, `V66M`) are not counted as numbers.
- **Every result file a shot names is read by at least one claim.** The ledger verification in
  `plan.py` then confirms the file exists, its columns exist, and the values match before anything
  renders. `check` rejects a shot that names a file no claim reads.
- **Files may be absolute or relative** to the storyboard folder. Schema-level rules are enforced by
  `check` (at `plan.py` time); anything that needs the file's contents (missing file, missing column,
  peak not in the trace, zoom outside coordinates) is enforced at build time by `layers`, which
  raises `ValueError` and fails the run before the stage renders.
- **Cues.** Each visible element carries a cue id. If the beat names the element (`cues:
  [{'on_word': …, 'action': 'show', 'target': …}]`), it lands on that word; otherwise items stagger
  from the shot start (`start + LEAD + 0.25 + step·order`), like `_chart_layers`. Beats may also
  pre-target an element that appears in a later shot (`targeted`) for cross-shot layers.

Working copy of the skill (with test storyboards, result files, silent speech, stills):
`packs/areas/skill/` and `packs/areas/tests/<kind>/`.

## 1. `route` — a reaction route as a tree rooted at the target

```jsonc
{
  "kind": "route",
  "target": {"ref": "tgt", "label": "4-Methoxybiphenyl"},        // label may carry locant digits
  "compounds": {
    "tgt": {"label": "4-Methoxybiphenyl", "smiles": "COc1ccc(-c2ccccc2)cc1"},
    "sm":  {"label": "4-Bromoanisole",    "smiles": "COc1ccc(Br)cc1"},
    "i1":  {"label": "Aryl boronic acid", "smiles": "COc1ccc(B(O)O)cc1"},
    "sm2": {"label": "4-Iodoanisole",     "smiles": "COc1ccc(I)cc1"}
  },
  "routes": [
    {"id": "a", "label": "Route A", "steps": [
      {"id": "a1", "from": "sm", "to": "i1",  "condition": "B2Pin2, Pd, 80 °C", "score": "step_a1"},
      {"id": "a2", "from": "i1", "to": "tgt", "condition": "Suzuki, PhBr",     "score": "step_a2"}
    ]},
    {"id": "b", "label": "Route B", "rejected": true, "steps": [
      {"id": "b1", "from": "sm2", "to": "tgt", "condition": "Ni, 120 °C", "score": "step_b1"}
    ]}
  ]
}
```

- Target sits at the left root in an accented box; each route is a branch flowing right, edges
  pointing at the compound they produce (so the last edge always points into the target).
- Each edge carries its condition label (22 px, muted) and a score chip fed from the ledger
  (`score` is a claim id; `show` is preferred, else the value to 2 decimals). A legend line at the
  bottom explains both.
- The tree grows step by step on cue words: a step's edge draws on (line grows, arrowhead rides the
  tip) and its `to` compound rises in. A `rejected` route renders dimmed at 0.36 opacity with its
  condition struck through, tagged `· REJECTED`.
- Explicit cue targets: `'target'` + target label; step id, `route/<route id>`, `route/<id>/<step id>`,
  the `to` compound's label, or the route id (fires the route's first step).
- `check` rejects: unknown claim id on `score`; non-numeric score claim; SMILES that do not parse;
  `from`/`to` naming undefined compounds; missing condition; numbers in labels/conditions that are
  not ledger forms; more than 8 compounds, 6 steps, or 3 routes.

## 2. `spectrum` — a two-column trace that draws as it is spoken

```jsonc
{
  "kind": "spectrum",
  "file": "nmr.csv",                        // two columns, e.g. ppm,intensity — the trace
  "title": "1H NMR · predicted, CDCl3",
  "x_unit": "ppm", "y_unit": "a.u.",
  "reverse": true,                          // NMR convention: axis runs high → low
  "peaks": [
    {"near": 7.82, "claim": "peak_ha", "side": "left"},    // side: "left" | "right" | omit (centred)
    {"near": 3.41, "claim": "peak_om"},
    {"near": 1.06, "claim": "peak_me"}
  ]
}
```

- Axes with units, round tick labels, hairlines. The trace draws on over `draw_seconds` (default
  half the shot, 1.2–2.4 s) from its cue (`target: 'trace'`, or staggered from the shot start);
  reversed files draw high-x → low-x so the draw follows the axis.
- Peak labels are read from the file: `layers` finds the loudest point within `tol` (default 2.5 % of
  the x-range) of `near`, requires it to stand at least 5 % of the y-max above the local floor
  (noise is rejected), and labels it with the x value — matching the claim's `show` if present.
  The label rises in exactly when the trace reaches the peak. A dashed drop line and an accent dot
  mark each labelled peak.
- Each peak must carry a `claim` from the ledger that reads that row of the spectrum file (e.g.
  `{"locator": "csv:ppm=7.82:intensity", "value": 0.628}`) — the ledger anchors the position, the
  file supplies the label.
- `check` rejects: a shot file no claim reads; a peak without a claim, with a claim not in the
  ledger, or whose claim reads a different file; non-numeric `near`; bad `side`; numbers in the
  title that are not ledger forms; more than 6 peaks. `layers` raises on: missing file, fewer than
  two columns, non-numeric columns, fewer than 8 points, no point near `near`, no clear peak there.

## 3. `tracks` — annotation tracks with a pan/zoom window

```jsonc
{
  "kind": "tracks",
  "file": "annotation.csv",                 // columns: name,start,end,kind[,track]
  "unit": "bp",
  "window": {"start": 800, "end": 16800},   // the initial view
  "zoom": {"start": 2380, "end": 2440},     // where the window pans/zooms on cue
  "sequence": {"file": "region.csv", "limit": 120},   // two columns: pos,base — letters for zooms
  "markers": [{"pos": 2412, "label": "V66M", "claim": "var1"}]
}
```

- One bar per `track` value (rows without a `track` column share one track), coloured segments by
  `kind` (`gene`, `exon`, `repeat`, `domain` styled; anything else neutral), name labels inside
  segments that are wide enough (hidden below 80 px). A position ruler re-spaces itself as the
  window moves (round 1/2/5 ticks, `k`/`M` suffixes). Rows with `kind: "marker"` carry positions,
  not spans, and are skipped as segments.
- The window glides to `zoom` on its cue (`target: 'zoom'`, or 0.9 s after the shot start) with an
  ease-in-out; segments clip, markers and the ruler ride along.
- Sequence letters (from the two-column `sequence` file) fade in only while the window span is under
  `limit` (default 120) — letters never appear at locus scale and are never spelled in narration.
- Mutation markers: accent triangle + label at `pos`; the marker's `claim` must be a ledger claim
  whose value equals `pos` and which reads a row of the annotation file (e.g.
  `{"locator": "csv:name=V66M:start"}`).
- `check` rejects: annotation file not covered by the ledger; non-numeric or inverted
  `window`/`zoom`; markers without numeric `pos`, without a claim, with a claim that reads another
  file; labels over five words or with unledgered numbers; more than 6 markers; a `sequence` without
  a file. `layers` raises on: missing annotation/sequence file; missing `name,start,end,kind`
  columns; non-numeric or `start ≥ end` positions; more than 4 tracks, 24 segments, or 150 rows;
  `zoom` outside the file's coordinates; `window` showing none of the file; marker `pos` ≠ claim
  value.

## 4. `lattice` — a crystal cell as a clean diagram

```jsonc
{
  "kind": "lattice",
  "file": "mo_s2.csv",              // CSV: element,x,y,z (fractional) — or a .cif (read with gemmi)
  "turn": true,                     // slow oblique turn, ~0.1 rad/s (set "turn": false to hold)
  "theta0": -0.55, "omega": 0.1,    // start angle and turn rate (optional)
  "cell_claims": {"a": "cell_a", "b": "cell_b", "c": "cell_c",
                  "alpha": "cell_alpha", "beta": "cell_beta", "gamma": "cell_gamma"}
}
```

- Unit cell edges as hairlines; atoms as circles sized by covalent radius and coloured per element,
  drawn with their periodic images across a and b so the lattice reads as extended (≤150 atoms,
  trimmed to fit). Painter-sorted by depth each frame; nearer atoms draw larger and more opaque.
- The oblique projection turns slowly: the cartesian XY plane rotates about Z in-plane and cartesian
  Z stands up on screen, so layered cells read as stacked layers.
- Legend by element (swatch, symbol, name) and, when `cell_claims` is given, one quiet info block
  with a, b, c (Å) and α, β, γ (°) — every value straight from its claim.
- For a CIF the cell comes from the file and any `cell_claims` are cross-checked against it at build
  (mismatch → the run fails); for a CSV the cell comes from the claims, so `cell_claims` is required.
- Atom groups cue by element: targets are the symbol (`'Mo'`), the element name, or `element/Mo`;
  the cell edges rise on `'cell'`/`'unit cell'` or at the shot start.
- `check` rejects: file not covered by the ledger; a CSV without `cell_claims`; unknown
  `cell_claims` keys; claims not in the ledger or non-numeric. `layers` raises on: missing file;
  unreadable CIF (gemmi needed); CSV missing `element,x,y,z`; non-numeric coordinates; more than
  150 sites; an unusable cell (non-positive lengths, angles outside 5–175°); a CIF whose cell
  disagrees with a `cell_claims` value.

## 5. `panel` — result images shown honestly

```jsonc
{
  "kind": "panel",
  "images": [
    {"file": "before.png", "caption": "before annealing",
     "scale": {"claim": "um_px", "microns": 10}},
    {"file": "after.png", "caption": "after annealing",
     "scale": {"claim": "um_px", "microns": 10},
     "zoom": {"x": 0.56, "y": 0.52, "w": 0.24, "h": 0.24, "on": "after"}}
  ]
}
```

- One to three images side by side, fitted without distortion into the slot, each in a hairline
  frame with a small caption below. No camera move — the only motion is the pack's own rise-ins.
- Scale bar: the `scale.claim` carries micrometres per pixel (verified against its source file by
  the ledger, e.g. `{"locator": "text:um_per_px = ([\\d.]+)"}`); `microns` picks the bar length to
  draw; the bar's on-screen pixel width is computed from the claim value and the native/display
  sizes, and the bar is labelled `"10 µm"`. A bar that lands under 4 px or overflows the image is
  rejected at build.
- Zoom on cue: an accent region rect on the image and a magnified inset (top-right, background
  cropped from the same data URL, no distortion) rise in on the cue (`on` names the cue target;
  default staggered).
- Images are embedded as data URLs in the layer dict (PNG or JPEG, ≤8 MB each); `layers` reads the
  native size from the header, so the storyboard never states it.
- `check` rejects: more than 3 images; missing file names; captions over six words or with
  unledgered numbers; a scale without a claim, an unledgered claim, a non-numeric claim or a bad
  `microns`; zoom fractions outside 0–1.

## Verification

Each kind has a full 15 s storyboard test in `tests/<kind>/` (storyboard, claims, result files,
silent `speech/B1.wav`/`B2.wav` at a −60 dBFS noise floor — pure digital silence breaks the
loudnorm pass and makes the word aligner hallucinate). With the video venv, from `skill/scripts/`:

```
python plan.py   ../../tests/<kind>/storyboard.json     # plan gate passes (and rejects wrong boards)
python timing.py ../../tests/<kind>/storyboard.json     # builds stage.json (build-time gates live here)
python sound.py  ../../tests/<kind>/storyboard.json
node ../stage/stage.mjs ../../tests/<kind>/stage.json out.mp4 --web <ui/web> \
     --browsers ~/.sci/cache/playwright --ffmpeg <ffmpeg> --no-video --stills 0.9,1.6,2.4,3.0 \
     --stills-dir ../../tests/<kind>/stills
```

Set `AGSCI_WHISPER_MODEL=zzz` for silent test wavs so word times fall back to the deterministic
spread instead of hallucinated alignments. Rendered stills are in `stills/<kind>/`.
