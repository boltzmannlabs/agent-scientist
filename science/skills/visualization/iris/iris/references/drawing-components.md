# Editable biological drawings

## Begin with a landmark

Identify the view needed to read the measurement. Use the actual specimen, annotation, anatomical reference or documented model. Write down the endpoints and what the reader must distinguish. If a structure varies by taxon, stage or viewing angle, check that specific case. Treat the supplied artwork as editable construction examples. See [anatomical decisions](illustration.md) and [cartoons with data](cartoons.md).

With the [renderer environment](figure-starters.md), run these from a working folder.

```sh
python "$S/scripts/figures.py" library --journal nature --width-mm 183 --out drawings
python "$S/scripts/figures.py" library --journal nature --width-mm 89 --out small-drawings
python "$S/templates/plates/landmarks.py" blade-example
```

Inspect `drawings/figure.svg` and `blade-example/blade.svg`. Each motif is a named vector group with component groups inside it. Text remains editable. `art.json` or `landmarks.json` records anchor positions in mm. Update the function and regenerate the drawing if a landmark changes. An SVG editor can move a motif without updating associated measurements.

## Adapt one drawing

[landmarks.py](../templates/plates/landmarks.py) is a complete low-level example. The [drawing functions](../templates/plates/art.py) use [Canvas](../templates/plates/canvas.py). Each function receives the canvas first. Page x increases to the right and y increases downward. Dimensions and marker diameters are in mm. Font sizes and strokes are in points. `Style.role(key)` returns a palette color and symbol. `Frame.pt` transforms anatomy and anchors together. `Frame.path` uses one start point followed by cubic Bézier control triples. The widths in the following calls describe the motif’s local coordinate frame, not necessarily an anatomical dimension.

```python
green = style.role("plant")[0]
blade = art.leaf(page, 7, 23, 54, green)
art.dimension(page, blade["base"], blade["tip"], -15.7, "Blade length")
art.leader(page, blade["midrib"], (56, 37), 64, "Midrib")
```

This example defines the chord from blade base to tip and excludes the petiole. A curved midrib length would require a different measurement and a different guide. Do not convert the schematic chord to biological units. If the source contains the actual length, draw one scaled dimension per record using a common physical conversion. Preserve unmeasured features as schematic. Carry the record key, quantity and endpoint definition into the adjacent plot. Confirm the final landmark positions after rotations, resizing and mirroring.

| Component after `page` | Useful returned anchors | What to adapt |
|---|---|---|
| `cell(x,y,w,membrane,nucleus,organelle)` and `mitochondrion(x,y,w,c)` | membrane, nucleus, nucleolus, mitochondrion, outer, fold | Cell boundary, section plane and organelle arrangement. A small organelle can omit its fold. |
| `bilayer(x,y,w,h,c)`, `ligand(x,y,w,c)`, `receptor(x,y,w,state,membrane,protein,signal)` | outside, inside, midplane, pocket, tail, ligand when present | Keep both leaflets, sidedness, binding geometry and evidence status. This hypothetical receptor conveys no sequence or atomic structure. |
| `leaf(x,y,w,c)` and `shoot(x,y,w,phase,c)` | petiole, base, tip, midrib, left, right | Replace leaf shape, venation, attachment and developmental landmarks. Match anatomical views across time. |
| `cap(x,y,w,c,surface,view)` | margin, stipe, surface or apex | Gills or pores in an underside or sectional view. Check attachment and section plane for the depicted taxon. |
| `chromosome(x,y,w,c)`, `feature(x0,x1,y,h,c,strand,arrow)`, `domains(x,y,w,h,length,regions,colors)` | centromere, end, five_prime, each domain’s boundaries and center | Use the duplicated chromosome only when appropriate. Keep schematics, bases and amino acids on explicitly labeled scales. |
| `topology(x,y,w,pairs,c)` | four literal tip codes | Give two disjoint pairs such as `("AB","CD")`. Rotate the diagram without changing pair membership. Distances are schematic. |
| `dimension(start,end,offset,word)` and `leader(anchor,elbow,x,word)` | endpoints, ticks, label and elbow | Pick visible endpoints. Clear the contour, preserve the measured direction and inspect the finished proof. |

## Draw a new organism

1. Make a local model. Define the midline, major joint or attachment, front and back, and the visible silhouette. Use `@art.component` on an original drawing function so the exported paths form a group. Return a dictionary of named anchors. Return `None` for details that genuinely disappear at small sizes.
2. Use a small number of controlled contours. Apply palette tints to separate surfaces. Use an outline or hatch where color alone would be ambiguous. Keep details that clarify identity or measurement. Remove texture before shrinking it into noise.
3. Place features **from the structure**. Evaluate a point on the actual curve before starting a branch or a measurement guide. Use the same local transform for every point and control handle. Verify laterality and the outside/inside relationship after mirroring. Redraw the anatomy for a new view.
4. Tie the measurement to the data. Use `page.record(key,x,y,value,kind,...)` as the `gid` of a mark. Register actual shape/color keys via `style.identity`. Use the same joins and scales for marks, callouts, counts and the accessible description. For multiple views, specify a distinct kind and the same biological key. Distinguish display aliases from original IDs.
5. At minimum, inspect the detailed view, the smallest appearance, a silhouette and grayscale. Verify each guide, opening and branch at final size. Compare the drawing with a reference with the labels hidden. Reject an illustration that adds unsupported specificity or hides the observation. Rebuild the source after review.

## Boundaries of the artwork

These are original schematic constructions for learning how to draw and link evidence. The examples use general anatomical vocabulary from OpenStax on [eukaryotic cells](https://openstax.org/books/biology-2e/pages/4-3-eukaryotic-cells), [membranes](https://openstax.org/books/biology-2e/pages/5-1-components-and-structure) and [leaf structure](https://openstax.org/books/biology-2e/pages/30-4-leaves), and the Australian National Botanic Gardens on [spore-bearing surfaces](https://www.anbg.gov.au/fungi/ascomycetes-basidiomycetes.html). Verify the target organism against its own evidence. Preserve source credits, permission terms and AI-assistance records. Consult [journal artwork policies](journals.md) before using illustrated work for a submission.
