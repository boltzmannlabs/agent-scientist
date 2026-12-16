# Reaction schemes

A scheme is a display composition, not reaction inference, atom mapping, balancing
or mechanistic validation. Use `write_views` with stable view and occurrence IDs.
The same molecule may appear in multiple occurrences; evidence uses molecule and
atom IDs, never occurrence IDs. Mechanistic electron-flow overlays are unsupported.

## Small example

```json
{"views":[{"id":"reaction","kind":"scheme","title":"Oxidation",
 "items":[
  {"id":"a","kind":"molecule","molecule_id":"alcohol","caption":"Alcohol"},
  {"id":"b","kind":"molecule","molecule_id":"aldehyde","caption":"Aldehyde"}],
 "connections":[{"id":"ab","from":{"item":"a"},"to":{"item":"b"},
   "arrow":"forward","above":"Oxidation"}],
 "explanation":"Illustrative transformation; conditions not specified."}]}
```

Supply `report_id` and `expected_revision` separately. For file input put the same
payload in `data_path`. Full view upserts replace that view, retaining other tabs.

## Items and groups

- `molecule`: `molecule_id`, optional `representation:"2d"|"3d"` (default 2d).
  Use `"3d"` only when the user explicitly requests interactive 3D; it requires stored
  geometry. Optional `orientation:[yaw,pitch,zoom]`
  sets the initial orientation in radians and zoom (0.3–4). Native drawings retain
  atom selection; 3D drag rotates and wheel zooms within its fixed box.
  Optional `depiction` overrides this occurrence’s 2D layout; see [Molecules](molecules.md).
- `text`: `text`, optionally `molecule_id`. Use for authored formulae/abbreviations.
  The viewer does not derive formula units from disconnected structures.
- `image`: `asset_id`, required descriptive `alt`, optionally `molecule_id`.
  A linked image selects the whole molecule. It does not acquire atom coordinates.
- Every item has `id`, optional `caption`, `size:[width,height]` and `position:[x,y]`.
  A molecule's default caption is its title. Empty caption suppresses it. Other
  items have no caption unless supplied. Units are logical diagram units.
- `groups:[{id,item_ids,separator:"plus"|"none",position?}]` arranges items in order.
  Each item belongs to at most one group. Nested groups are unsupported. Position
  the group rather than its children. Items, groups and connections share one ID namespace.

## Connections and layout

`connections` contain `id`, `from`, `to`, optional `arrow`, `above`, `below`, `via`.
Endpoints are `{item:"id"}` or `{group:"id"}`. An optional `anchor:[u,v]` (0–1)
attaches to a location within the target's drawing box; omission uses its boundary.
Atom/bond endpoints are not implemented.

Arrow presets: `forward` (default), `equilibrium`, `reversible`, `resonance`,
`retrosynthetic`, `blocked`. `equilibrium` uses opposing half-heads; `reversible`
uses two opposing full heads. Use `forward` for a one-way reaction, including a
separately authored return reaction. Route shape is independent of arrow meaning.
`via:[[x,y]]` gives a quadratic control point; multiple points give a polyline.
Omitted or empty `via` uses automatic routing.
Keep conditions short. Labels over 85 characters move intact to numbered notes
in the figure, including legacy step labels. Optional view `summary` and `explanation` are available in the bottom evidence panel;
they are not included in the SVG export. Text items, captions and arrow
labels remain visible in the diagram.

`layout` defaults to `{kind:"flow",direction:"right"}`; direction may be `down`.
Flow keeps branch ranks together, routes return edges around occupied boxes, and
packs disconnected components. Simple chains can wrap into a serpentine sequence
when that uses the panel better. Connections still determine reaction order.
Use `{kind:"cycle",order:["a","b","c"]}` to specify the ring of top-level
items/groups on a true circle. Adjacent connections follow trimmed circular arcs;
equilibrium/reversible shafts are concentric, with tangent arrowheads. Explicit
positions, anchors or nonempty `via` routes override automatic circular routing.
Connections targeting a member of a ring group attach to that member's boundary.
An unconnected item can occupy a clear central inset (for example,
a 3D ligand); attached items are placed beside the ring. `{kind:"manual"}` requires
positions on all top-level items/groups. Explicit positions and routes are retained.

Arrows use compact, label-dependent spacing. Captions sit below the drawings.
Automatic compositions adapt to the panel dimensions and fit completely on opening
and resizing; pan/zoom remains available for detail. `render_view` uses a fixed
1000 × 650 layout target, so its composition may differ from a narrow viewer panel.
Labels seek clear space on their requested side, falling back to the other side
when necessary. Diagnostics flag overlapping boxes, obstructed paths and labels
that still need space; they cannot guarantee a crossing-free graph. Dense schemes
may need shorter captions, separate views or explicit positions/routes.

## Retained artwork and previews

Pass `assets:[{id,file}]` alongside `views` in `write_views`. Inline paths must be
absolute; paths in a `data_path` payload resolve beside that JSON. Imports and views
are validated/published together. SVG, PNG and WebP are retained in the report, so
later removal of the input file does not break display. Limits: 8 MiB per asset,
32 MiB per import/report, 100 assets. SVG accepts a static subset (basic shapes,
text, groups, gradients and clips); scripts, external references, embedded images,
foreign objects and unsupported CSS/XML fail with an error. Rasterize unsupported
artwork externally if needed. Do not submit image bytes in conversation.

`inspect_report(section:"assets")` returns metadata without image data.
`render_view({report_id,view_id,expected_revision?,diagnostics_only?})` returns revision, dimensions,
layout warnings and an embedded self-contained `image/svg+xml` resource. It does
not write an export file or change the report. It currently supports schemes only.
Native 3D appears at the authored initial orientation in this static preview.
Set `diagnostics_only:true` to return the same metadata directly in
`structuredContent` without the SVG resource; the default is false.
Use diagnostics-only output for programmatic layout checks. Visual inspection is
optional unless requested; an empty warning list does not establish publication
quality. Hosts differ in SVG-resource preview.

Legacy `steps:[{from:[moleculeIds],to:[moleculeIds],label?,arrow?}]` is supported as
row shorthand and uses the same compositor. Supply steps OR items, never both;
do not mix legacy steps with groups, connections or layout.
