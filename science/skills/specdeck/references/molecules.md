# Molecules, groups and 3D

Submit structures as **SMILES or CXSMILES**, using `open_report` for a new report
or `write_molecules` for an existing report. No spectral data is required:

```json
{"id":"structures","title":"Proposed product",
 "molecules":{"product":{"smiles":"CC[C@H](O)[C@H](C)O |o1:2,4|","title":"Relative diol"}},
 "views":[{"id":"structures","kind":"molecules","title":"Proposed product","molecule_ids":["product"]}]}
```

Ordinary stereochemical SMILES specifies configurations. CXSMILES `OR` stereo
groups express an unresolved single stereoisomer with the relative relationships
preserved; `AND` groups express mixtures, not an unknown single enantiomer. The
indices in the CX block are zero-based **input SMILES indices**, not SpecDeck IDs.
Do not invent absolute configuration. CX coordinates and non-tetrahedral/atropisomer
stereo are not supported in this first version; submit ordinary molecular topology,
supported stereo and separately labelled coordinates. Trailing molecule names are
not accepted. Reaction SMILES must be split into molecule records and scheme steps.

`title` is the displayed molecule name. Optional `summary` (up to 2,000 characters) is a short scientific takeaway; `explanation` gives fuller interpretation or qualification. Both appear in the molecule explanation card in galleries and reaction schemes. `context` retains background for agents; `details` stores freeform supporting metadata. Molecule and atom selections show linked evidence.

## Stable atom identities

SpecDeck expands hydrogen atoms once and stores an explicit graph. Retrieve its atom table, graph, stereo notes, groups and any depiction or geometry with `inspect_molecule`, or export the same records when adding molecules with `write_molecules(export_path: …)`. All atom IDs, including hydrogens, are
scoped to the molecule. The table includes `bonded_to` and 2D drawing positions;
those drawing coordinates are not physical 3D coordinates. Hidden 2D hydrogens
remain separately selectable through the atom inspector and 3D view.

Do not submit authored graph/atom/bond tables as molecular input. SMILES/CXSMILES
creates the graph; use returned atom IDs for subsequent groups and coordinates.
Do not rebuild from canonical SMILES and assume that atom numbers still match.
The stored graph preserves tetrahedral configuration relative to its bond order,
double-bond stereo and enhanced stereo groups; it is produced by the runtime.

To get stored atom IDs when adding molecules, set `write_molecules(export_path: …)`: the new JSON file contains `{revision, molecules}`, keyed by submitted molecule ID. For later inspection or the Python helper below, use `inspect_molecule(export_path: …)` to export `{revision, molecule}`.

## Updating a molecule

Edit metadata, groups, depiction or geometry with `update_records`. Setting `geometry:null` removes the conformer but retains hydrogen correspondence; switch affected 3D views to 2D in the same batch.

```json
{"report_id":"<report_id>","expected_revision":"<revision>",
 "updates":[{"target":{"section":"molecules","id":"product"},"set":{"groups":{
   "methylene":{"label":"CH2 protons","atom_ids":["a10","a11"]}
 }}}]}
```

The example IDs are illustrative: inspect the actual molecule first. Groups are
named atom selections, not automatic symmetry/equivalence claims. Resonances can
reference individual atoms or groups; see [evidence](evidence.md).

## Custom 2D depiction

Prefer automatic molecular drawings. Use `depiction` only when they cannot
communicate the required structure or conformation. Preserve stored stereochemistry
and visibly qualify representative or proposed spatial arrangements.

`depiction:{coordinates:{atom_id:[x,y]},bonds?:[{from,to,style:"wedge"|"hashed"}]}`
requires coordinates for every `visible:true` atom from `inspect_molecule`.
Custom `depiction.coordinates` use arbitrary drawing units, x right and y up. Returned `atoms[].x/y` use SVG pixels, x right and y down. To reuse visible atom positions, map `[x,y]` to `[x,-y]`; existing `depiction.coordinates` need no conversion. Bond overrides reference
existing single or coordination bonds: `from` is the narrow end, wedge towards the
viewer and hashed away. Other bonds render automatically. Metal depth cues illustrate
geometry; they do not establish coordination stereochemistry.

Set the molecule's `depiction` with `update_records`; remove it with `unset:["depiction"]`.
After changing a custom 2D depiction, call inspect_molecule with preview:true to check the saved drawing.
A scheme occurrence may override the complete depiction without changing its molecule
or evidence links. Occurrence overrides require 2D. Depictions do not alter 3D geometry.

## One 3D conformer

Geometry contains `unit:"angstrom"`, a descriptive `method`, and `coordinates`
keyed by atom ID with `[x,y,z]` values for every atom, including H. Calculate it
externally using the inspected graph. No conformer calculation runs inside MCP.

```python
import sys
sys.path.insert(0, "<absolute-plugin-root>/scripts")
from molecule_io import load_molecule, write_geometry
from rdkit.Chem import AllChem

record, mol = load_molecule("/work/product.json")
method = (record.get("geometry") or {}).get("method", "ETKDG")
if mol.GetNumConformers() == 0:
    assert AllChem.EmbedMolecule(mol, randomSeed=42) == 0
status = AllChem.MMFFOptimizeMolecule(mol)
# Assess convergence/parameters; choose a different scientific method if needed.
write_geometry(record, mol, "/work/geometry-update.json",
               method=f"{method}; MMFF94 optimisation status {status}")
```

Run through the [scientific launcher](science-runtime.md), then pass
`geometry-update.json` to `update_records`. The helper exports only a geometry
update, preserving labels, groups and assignments. Do not remove/recreate hydrogens
or reorder the graph. The method is an example, not a mandated analysis method.

Coordinates must respect specified absolute/relative and alkene stereochemistry.
The first geometry fixes a reference correspondence for individually labelled CH2
hydrogens. Later geometry updates must preserve it; a swapped mapping is rejected.
A geometry does not resolve an uncertain experimental assignment. Review any earlier
individual-H assignments when first establishing geometry. Unspecified absolute
configuration remains unspecified, even when one representative geometry is shown.
No populations, exchange states or ensemble interface is implemented.

## Views, mixtures and schemes

For reaction compositions, see [schemes](schemes.md).

Create molecule tabs explicitly with `views`; choose their molecules, titles and order. A collection reuses records:

```json
{"id":"structures","title":"Components","kind":"molecules",
 "molecule_ids":["reactant","product"]}
```

Molecules display in 2D by default. Use `representation:"3d"` only when the user
explicitly requests interactive 3D; all displayed molecules must have geometry.

The spectrum-side panel offers all molecules by default; a
spectral view's `molecule_ids` restricts them, and `[]` hides the panel. Selected
linked evidence can bring its target molecule into an enabled selector.

Molecular selections supply chat context without modifying observations.
The report contract validates representation, not scientific truth.
