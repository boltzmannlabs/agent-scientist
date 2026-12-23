# Biological illustration

A good drawing answers a question that a label cannot. Decide what the reader should recognize, compare or measure before choosing the view. For instance, use the underside of a cap to distinguish gills from pores. A side view would hide the comparison.

## Establish what is known

1. Inspect supplied photographs, microscopy, annotations, structures and descriptions. For unfamiliar or taxon-specific features, check an appropriate anatomical reference or primary source. Record the source, view, life stage and limits. Draw an original interpretation and credit any reused assets according to their licenses.
2. List the few landmarks that define identity and topology. Which parts attach, branch, surround, overlap or pass behind each other? Choose the orientation that exposes those relationships. Label changes of view and section planes. For matched comparisons, fix pose and orientation before changing the feature of interest.
3. Separate **measured** geometry (e.g., two axes), **recognizable context** (e.g., a stylized cap) and **hypothesis** (e.g., an unverified product). State what is schematic. If only two dimensions were measured, a labeled ellipse is defensible. Surface ornamentation for that particular specimen requires further evidence. When anatomy is uncertain, simplify to the supported level and disclose the limitation.

## Check the view

- Inspect the source image itself. For a recognizable taxon or difficult feature, use a named specimen, field photograph or anatomical plate matching the stage, state and viewing angle. Use a second view to resolve hidden attachments. If external research is permitted, look up missing visual evidence. Record the photographer or collection, link, view and what it supports. Where evidence is missing, simplify and label uncertainty.
- Match a single coherent pose. Separate open and closed structures, resting and active positions, and near and far surfaces. Draw the boundary between connected parts along with the negative space between separated parts. A stripe is a surface marking and should not break the contour.
- Compare the final export to the reference in silhouette, at the suspect junction and at print size in gray. On revision, keep a matched crop of the earlier proof. Check that the data marks outside the illustration have stayed fixed. Retain evidence of any discrepancy and how it was resolved.
- In the full collection, use the `illustrate-science` skill’s `references/pose-review.md` and `scripts/landmarks.py` for feature-by-feature comparison. Otherwise align two visible anchors by translation, rotation and uniform scale. Compare an additional landmark and one gap or overlap. Avoid warping the reference to force agreement.

## Draw from landmarks

- **Block out the silhouette.** Sketch the axis or centerline, place attachments along it, then draw continuous contours. Start at tips, joints and changes in curvature. For a cubic Bézier segment, put its two controls along the departing and arriving tangents. Keep handles collinear at smooth joins. Preserve intentional corners. Test the silhouette without interior detail.
- **Use local geometry.** Give each component its own origin, scale, rotation and named anchors. Derive subparts and leader endpoints from those anchors. Build a leaf around a curved midrib, widen its margins away from the base, taper at the tip and branch veins from the midrib. The sample marker should follow the blade if its angle changes. See `plant()` in [R](../templates/evidence_template.R) or [Python](../templates/evidence_template.py).
- **Establish depth.** Draw far surfaces first, clip texture to its surface, then occlude it with foreground contours. Foreshorten details consistently with the viewing angle. Use a strong contour, lighter internal strokes, and tints of the same palette ink for relief. Reserve high contrast for the diagnostic feature. A tint for relief carries no numerical meaning.
- **Enlarge a feature deliberately.** Mark the source region on the parent, route fine leaders to the inset rim, and redraw the same feature at useful detail. Check side, orientation and continuity. Label an illustrative enlargement as schematic. Give a calibrated crop its own scale bar. In [mushrooms.R](../templates/spores/mushrooms.R) and [mushrooms.py](../templates/spores/mushrooms.py), compare the radiating blades with the openings clipped inside the second lens.
- **Redraw for the smallest appearance.** Keep only the identifying contour, patch, gap or junction at row size. Reuse the same parameterization, palette and orientation. Drop tiny texture before it turns into a solid block. A detailed main drawing and a simple row mark can describe the same object.

## Choose details for the subject

| Subject | Draw the relationship | Guard against overclaiming |
|---|---|---|
| Organism or organ | Show the diagnostic view, attach appendages to real landmarks and indicate the sampled tissue. Mark a cut before showing a section. | Avoid implying species identity, natural color, bilateral symmetry or relative size without evidence. |
| Cell or tissue | Draw the enclosing boundary and compartments before contents. Show which side of a boundary holds the signal. Identify the field or region measured. | A schematic cell count, spacing or intensity can look quantitative. State which features encode data. |
| Gene, transcript or chromosome | Align homologous landmarks across tracks. Use exon joins and strand direction consistently. Map genomic and transcript coordinates separately. | Exons joined after splicing no longer share genomic spacing. Declare scale changes and omitted spans. |
| Protein or molecular complex | Use a domain diagram for order and a labeled contact sketch for a proposed interaction. For an actual fold, use supplied or verified structural coordinates and state model status and view. | A freehand ribbon can imply measured geometry. Avoid invented residues, contacts, stoichiometry or atomic detail. |
| Species tree with traits | Read the supplied topology, derive tip positions once and join illustrations and data by taxon ID. Align tracks to those positions. | Preserve branch lengths and support where encoded. Distinguish unmeasured traits from inferred losses. |

## Calibrate only what can be measured

Use equal physical x and y units for morphometry. At a drawing scale of `s` units per µm, an object with axes `L` and `W` has drawn diameters `sL` and `sW`. A 5 µm bar spans `5s` in that same panel. Check the exported distances, including after resizing. For calibrated images retain pixel size, crop and resampling metadata. Correct anisotropic pixels before measuring. Without calibration use a schematic label or pixel coordinates, never an invented physical bar.

Keep labels and data layers editable. Use paths for contours, clipping masks for insets, and text objects for labels. Keep quantitative marks tied to source records in code even when polishing artwork elsewhere. If a photograph or illustration is supplied, preserve its provenance and put plotted data in a separate, registered layer.

## Inspect the drawing

Cover the labels and compare the silhouette, handedness, attachments and landmark order with the reference. Follow each leader to its endpoint. Cover the art and check which information disappears. If the answer is only decoration, simplify it or move the useful detail to the evidence.

For a difficult landmark, compare the same data with and without the sketch. Keep the measurement definition identical. [Test independent readings](proof-review.md#does-the-drawing-help) before treating an illustration as an improvement.
