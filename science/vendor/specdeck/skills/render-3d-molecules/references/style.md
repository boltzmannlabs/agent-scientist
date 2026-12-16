# SpecDeck molecular paper style

The default image is an isolated molecular object, with structural annotations only when requested. Use a transparent canvas plus a matching white preview, no floor, background plane, title block, caption, legend block, footer, border or provenance text. Keep a modest safe margin around atoms, surfaces and annotation extents. Frame the molecular content rather than an entire document page. Captions and methods can be supplied separately when requested; they never become default raster or SVG image elements.

## Materials

These sRGB hexadecimal values reproduce the accepted prototype; convert to linear RGB for Blender shader inputs. Retain lighting and colour management from an existing accepted scene when supplied. For a new scene, use broad area lights with a stronger key and weaker fill, modest world illumination and an orthographic camera. Tune against the preview for soft shading without glossy highlights; preserve the chosen settings in the saved scene.

| Component | Colour |
| --- | --- |
| Carbon | `#646B70` |
| Hydrogen, including coupling endpoints | `#EBEAE6` |
| Nitrogen | `#4169B4` |
| Oxygen | `#B94B43` |
| Covalent bonds | `#B8C4C3` |
| Selected carbon/path atoms | `#288D91` |
| Selected bonds | `#62A5A5` |
| Receding contextual carbons | `#B5BBBE` |
| Hydrogen-bond dashes | `#4795AC` |
| Positive orbital phase | `#3C9DA8` |
| Negative orbital phase | `#ABB9C7` |

Satin prototype: roughness 0.44, metallic 0, specular IOR level 0.28. Use soft dimensional lighting, no outlines. Default carbon is graphite; teal indicates an intentionally highlighted region. Honour requested colour overrides. Elements outside this table need a documented element palette, not a fallback that silently depicts them as carbon.

Prototype atom radii in scene units proportional to angstroms: C 0.31, H 0.19, N 0.32, O 0.33. These are visual sizes, not quantitative atomic radii. Covalent cylinders: 0.085 for heavy single bonds, 0.065 for H bonds, 0.060 for double-bond cylinders, with 0.17 cylinder separation. These values are style defaults; crowded cases can use documented overrides without altering molecular geometry.

Hide nonessential hydrogens when useful; retain those that define the scientific feature. Keep atom and bond proportions consistent across comparison panels. Do not rescale separate molecules independently when the comparison encodes physical size or a shared intermolecular contact.

## Structural annotations

Allowed when requested: atom IDs, H6/H7a, a coupling value, a donor/acceptor label, a distance or angle attached to its feature, orbital phase signs, a reaction arrow. Use short labels with legible contrast and leaders that stop near their target rather than crossing other labels or obscuring bonds. Phase colours/signs are not charge labels.

Use editable vector text over an embedded transparent molecular render. Obtain label anchors from the final camera projection. Any cropping/resizing must transform those anchors identically. Inspect the figure at its intended final size; a large source PNG does not guarantee readable paper-scale labels.
