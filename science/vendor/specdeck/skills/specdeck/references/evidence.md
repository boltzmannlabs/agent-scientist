# Evidence links and shared entities

Reuse entities for shared identities; use direct molecular targets when no shared identity is needed. These examples illustrate linking choices, not required entity kinds. Entity kinds and `details.properties` are descriptive metadata, not processing rules. Evidence links are optional for display.

| Situation | Linking approach |
| --- | --- |
| Same resonance observed in several experiments | Reuse a resonance entity; assign supported atoms or atom groups. |
| Same ion tracked across scans | Reuse an ion entity; leave its molecular assignment open until supported. |
| Chromatographic peak attributed to a component | Link the peak observation to the supported molecule, directly or through a component entity. Reuse that entity across measurements when correspondence is supported; retain uncertainty and coelution qualifications. |
| IR band attributed to a functional group | Link directly to the supported molecular atom group. |
| Distinct signals supporting the same molecule | Keep identities distinct; link each to its supported molecular target. |
| Repeated unidentified feature | Reuse an unassigned entity when correspondence is supported. |

Each `group_id` in these examples must name a group in the referenced molecule's `groups`; see [molecules](molecules.md).

## Direct molecular evidence

```json
{"id":"carbonyl-band","title":"Proposed carbonyl stretch","summary":"Resolved IR band",
 "anchor":{"dataset_id":"ir","kind":"point","coordinates":{"x":[1718]}},
 "targets":[{"molecule_id":"product","group_id":"carbonyl"}]}
```

Use `atom_ids` or `group_id`, not both. Omit both for a whole-molecule link.
Direct links do not assert NMR equivalence or a resolved stereospecific assignment.

## Shared entities, including NMR resonances

```json
{"entities":[{"id":"r-methyl","label":"Methyl protons","kind":"nmr_resonance","details":{"properties":{"nucleus":"1H"}},
 "assignment":{"mode":"collective","targets":[
   {"molecule_id":"product","group_id":"methyl"}
 ]}}],
 "annotations":[{"id":"methyl-1d","title":"Methyl protons","summary":"Observed multiplet",
 "anchor":{"dataset_id":"proton","kind":"region","coordinates":{"x":[1.1,1.3]}},
 "entities":[{"entity_id":"r-methyl","axis":"x"}]}]}
```

Omit `axis` when the entity describes the observation as a whole.

A 2D observation can bind different resonances to x and y; multiple observations
may bind the same resonance. The measured coordinates remain on observations,
not forced to one shared shift. Store fit/line measurements in the observation’s `details.measurements`. Omit `assignment` while an entity is unassigned. Use `inspect_report` with `section:"annotations"`
and `entity_ids:["id"]` to retrieve linked observations across spectra, with pagination. Omit an observation's
`entities` field or use `entities: []` when it has no entity links.

Assignment modes:
- `exact`: one identified atom (or a one-atom group), or one whole molecule.
- `collective`: every selected atom contributes.
- `ambiguous`: one of the selected atoms; which one is unresolved.

An exact atom ID alone does not prove a pro-R/pro-S assignment. Cite the evidence
and establish its stereo/geometry correspondence before claiming that specificity.
The viewer labels assignment modes and shows candidate atoms for ambiguity.

## Alternative assignments

When entities belong to distinct atoms or atom groups but the pairing is unresolved,
list the complete alternatives. Each target assigns all its atoms together within
that possibility; the alternatives express which target is correct. For two CH2
protons, use one H atom per target. For two methyl resonances, use each methyl's
three-H group as a target. Example with inspected group IDs:

```json
{"entities":[{"id":"r-a","kind":"nmr_resonance","details":{"properties":{"nucleus":"1H"}}},{"id":"r-b","kind":"nmr_resonance","details":{"properties":{"nucleus":"1H"}}}],
 "assignment_alternatives":[{"id":"methyl-pair","alternatives":[
  [{"entity_id":"r-a","target":{"molecule_id":"product","group_id":"methyl-a"}},
   {"entity_id":"r-b","target":{"molecule_id":"product","group_id":"methyl-b"}}],
  [{"entity_id":"r-a","target":{"molecule_id":"product","group_id":"methyl-b"}},
   {"entity_id":"r-b","target":{"molecule_id":"product","group_id":"methyl-a"}}]
 ]}]}
```

Use named groups or explicit `atom_ids`. Each possibility addresses the same
entities and maps them to non-overlapping atom sets. Repeated possibilities are
invalid, including the same sets expressed with different group names or atom order.
An entity cannot simultaneously have a direct assignment and belong to an
alternative set. Resolve ambiguity by publishing a coherent report or removing
its alternative set before writing the now-resolved assignments. `remove_records`
rejects dangling references; it never removes linked evidence silently.

Geometry updates preserve evidence links. Viewer selections and highlights do not create observations or assignments.
