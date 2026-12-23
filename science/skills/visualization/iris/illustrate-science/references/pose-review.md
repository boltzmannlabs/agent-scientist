# Comparing an illustration with its source

Use this when a specimen must be recognizable, when a part looks wrong or when a feature carries the scientific claim. A generic icon usually needs only a visual check. A calibrated measurement needs the original units and calibration even if the picture looks convincing.

## Get the right view

1. Describe the visible relationship in one sentence. For example, “In sustained flight, the feet lie close under the closed tail.” Specify the taxon or structure, developmental stage, orientation, action and near side when they matter.
2. Inspect the supplied material. For missing evidence, if allowed, look for a museum specimen, a field guide with credited photographs, a primary paper or an appropriate reference atlas. Search by subject, view and state together. Open the actual image. Check the identification and caption on the source page. Retain the creator, link or local specimen ID, image dimensions, pose and any crop or orientation changes.
3. Choose one principal view with the needed landmarks visible. Use a second independent image to check the junction or hidden surface. Record one reason to reject a tempting alternative. Examples include a landing bird with legs lowered, a spread wing in place of a folded one, and a section cut in a different plane. When sources disagree, identify the state that accounts for the difference or mark the feature uncertain.
4. Draw new paths from the supported relationships. Respect restrictions on photography, tracing, redistribution and private specimens. Do not upload private material to visual search. Link to external sources and keep reference images out of public kits unless reuse is authorized.

## Check three things separately

| Check | Inspect | Repair |
| --- | --- | --- |
| Outline | Hide labels and interior details. Compare the sweep, thickness, taper, endpoints and open spaces at final size. | Redraw a continuous boundary through the joint. Keep a deliberate corner only where the subject has one. |
| Attachment and overlap | Follow the limb, vein, membrane or feather through the adjacent part. Which surface hides the other? Is there a visible gap? | Define related junctions together. Arrange surfaces back to front. Clip pattern to its supporting surface. |
| Relative placement | Choose two well-separated, unambiguous anchors and at least one additional visible point. Check the offset, order and side of the remaining point. | Correct the responsible part and its neighbors. Re-render at the same scale. Avoid independently stretching x and y or flipping handedness. |

Example from the [New Zealand Birds Online godwit collection](https://www.nzbirdsonline.org.nz/species/bar-tailed-godwit). Tony Whitehead’s October 2009 side view shows a narrow barred tail above the tucked feet. Noel Knight’s Kidds Beach flight photograph shows the overlap from another angle. A dorsal view with the tail fanned can clarify the barring, but gives a misleading width for this pose. Inspect the shape of the tail edge separately from the distance to the toe tips.

## Optional comparison report

Use the [local Python helper](../scripts/landmarks.py) with its adjacent HTML template. It runs offline with Python 3.12 and the standard library. It takes manually chosen landmarks. It does not identify a species or extract the points automatically.

- Export one or more drawing crops as PNGs. Use the saved plate as the source. For a revision, use the same crop bounds and render scale. Include a neighboring attachment and enough room for displaced points. Keep these images in the review folder. The HTML includes every listed drawing PNG.
- Independently mark the corresponding points on the primary reference and each export. Use pixels from the top left, x increasing right, y increasing down, after resolving any image rotation. Dimensions are width then height. List identical point names. Omit occluded landmarks across all views. If fewer than three reliable points remain, use the visual checks above.
- Keep the anchors stable across versions. A point used for alignment cannot test its own placement. To inspect an anchor, use a different pair or examine the contour and overlap directly. If the subject has articulated parts, compare a matching joint angle or use separate views. A rotated wing can move an intact tip a long way.
- Save a JSON file alongside the images. This short example uses fictional coordinates to show the format. Replace the dimensions, marks and observations. An optional `url` goes in a reference or context entry.

```json
{
  "subject": "Leaf blade",
  "pose": "Flat upper surface with the stalk at left.",
  "anchors": ["Base", "Tip"],
  "reference": {
    "credit": "Example specimen A, dorsal view",
    "use": "Base, tip and first branch",
    "size": [800, 480],
    "points": {"Base": [90, 250], "Tip": [710, 230], "Branch": [270, 240]}
  },
  "drawings": [
    {
      "name": "First proof",
      "image": "leaf.png",
      "size": [400, 240],
      "points": {"Base": [45, 125], "Tip": [355, 115], "Branch": [122, 119]},
      "observation": "The first branch appears too close to the base."
    }
  ],
  "limits": "The mounting angle differs slightly. Only visible landmarks were checked."
}
```

Run from the skill directory with a fresh output filename.

```sh
python scripts/landmarks.py review/leaf.json --out review/comparison.html
```

Open the HTML. Check the plain drawing, switch on landmarks, then check gray. The report aligns the two anchors by translation, uniform scaling and rotation. Each percentage measures the remaining point displacement relative to the anchor separation. Small changes in viewpoint, placement or landmark choice affect it. There is no universal pass threshold. Never treat this as a specimen measurement, a quality score or evidence for a hidden boundary.

## Finish a revision

Inspect the whole figure and the disputed detail at final size and enlarged. Compare the earlier and revised exports with the same reference. Confirm that labels, marks, units and panels outside the requested change remain intact. Record what changed, which source supports it and which aspects are still schematic. When a drawing changes, regenerate the crops and mark them again. Keep prior reviews distinguishable from the current artwork.
