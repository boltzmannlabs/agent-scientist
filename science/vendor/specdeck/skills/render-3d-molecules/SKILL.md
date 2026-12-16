---
name: render-3d-molecules
description: Create or refine static 3D molecular images in Blender for publication. Use for explicit 3D rendering requests or revisions to an existing 3D render.
---

# 3D molecular rendering

Explicit user instructions take precedence over these defaults. A generic molecule drawing, paper figure or orbital explanation does not establish 3D rendering intent. For interactive viewing, use this plugin's `specdeck` skill.

## Prepare

Identify the structure, requested features and output size. Reuse supplied coordinates and atom identities. Generate a labelled conformer when the request authorizes it; resolve missing scientific inputs rather than inventing experimental geometry, coupling values or orbital data.

For SpecDeck records, export with `inspect_molecule` and preserve its atom IDs, including hydrogens. For structure files, retain an explicit source-to-scene mapping. Read [rendering](references/rendering.md) for execution and exports, and [style](references/style.md) for the visual defaults. Read [features](references/features.md) when adding scientific annotations or surfaces.

## Compose

Default to the molecule alone on transparency, with satin materials and pale bonds. Include only requested structural annotations, such as atom IDs, contact distances, coupling values or orbital phase signs. Do not add titles, captions, footers, explanatory paragraphs, provenance or decorative framing. Captions belong in the manuscript; keep methods and scientific qualifications in metadata or the response.

Choose a view exposing the requested regions. Change the camera or rigid orientation, never internal geometry, to improve visibility. For camera refinement, compare meaningfully different views; do not present an unchanged view as an improvement. Consider a detail view when one camera is insufficient.

Inspect a preview at intended paper size for hidden atoms, projected bond order, contact crossings, orbital coverage and label collisions. Correct problems before final export.

## Deliver

Export tightly framed transparent PNG and matching white preview. Keep requested structural annotations editable in SVG, with a reproducible Blender scene, scene specification and provenance alongside. Honour requested formats and sizing.

Verify atom references, geometry preservation and complete outputs. Show the figure and link exports. State limitations outside the image; identify unavailable data or runtime support without claiming a completed render.
