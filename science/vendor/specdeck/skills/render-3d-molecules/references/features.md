# Scientific features

## Source geometry and atom identity

Keep a source-to-scene mapping keyed by molecule ID and stable atom ID; identifiers are molecule-scoped. Preserve the provided conformer, bond orders, charge and stereochemistry. A camera change preserves interatomic distances and handedness. A generated or optimized conformer is a new, labelled model, not a crystal structure. Retain its method and input provenance outside the image.

SpecDeck's exported explicit graph includes individually identifiable hydrogens. Do not canonicalize, remove/re-add hydrogens, or reorder it and assume correspondence survives. Use the plugin's molecule helper for external calculations. Check contact/path references against that graph before rendering.

## Couplings and highlighted regions

Represent a requested W or homoallylic pathway as an explicit ordered atom path. Preserve the difference between a geometric illustration and an observed scalar coupling. Copy measured J values only from supplied evidence; otherwise omit the numerical value. Highlight selected atoms/bonds with teal and use neutral white endpoint hydrogens. Recede surrounding carbons selectively without darkening the selected bonds or introducing yellow accents.

A camera should show the full selected path, endpoint atoms and relevant spatial relationship. Path visibility does not validate a coupling assignment.

## Hydrogen bonds

Use explicit donor, hydrogen and acceptor references. For intermolecular contacts, all participating structures need a shared coordinate frame and common scale. Do not independently centre or normalize each component. Calculate displayed distances and angles from the displayed coordinates, recording whether the source is experimental, computational or illustrative in metadata. Do not automatically call every short contact a hydrogen bond.

Render an explicitly requested contact with fine, spaced dashes, distinct from covalent bonds. Keep the donor hydrogen and acceptor visible; inspect dash/bond crossings. Add distance or atom labels only when requested or necessary for the requested annotation.

## Orbitals, pi systems and electron pairs

Support two distinct inputs: supplied calculated grids/meshes with method, orbital identity, isovalue and phase conventions; or explicitly requested schematic lobes/dots. Do not invent wavefunctions or silently substitute schematic shapes for requested calculated orbitals. Resolve an unspecified representation when it changes the scientific claim. Quantum calculation is a separate workflow.

Apply the same rigid transformation to molecular coordinates and orbital surfaces. Respect grid origin, axes and units. For schematic carbonyl pi-star, opposite sides of each atom have opposite phase and adjacent C/O lobes on the same side are opposite in phase. Sizes are illustrative unless derived from calculation. Keep the C=O atom identities and bond order legible.

For water electron-domain schematics, position lone-pair directions in 3D relative to the H–O–H plane; do not scatter dots in screen space. Distinguish idealized hybrid directions from actual localized molecular orbitals. For a conjugated pi-system, derive local orbital axes from the molecular geometry; use an oblique or local view when surfaces obscure the scaffold.

Keep schematic/calculated status, phase-not-charge explanation and calculation methods in provenance or the accompanying response, not a title, caption or legend block inside the image. Structural phase signs may appear on lobes when requested.

## Multiple structures and reactions

Align comparable regions and use a shared scale for comparisons or tautomer panels. Reuse atom correspondence only when established; different structures need explicit mapping. A reaction or equilibrium arrow illustrates the requested relationship and does not establish a mechanism or population. Put manuscript panel letters and prose in the manuscript unless explicitly requested as part of the figure.
