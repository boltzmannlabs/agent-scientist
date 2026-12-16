# Molecule highlights for PDFs

Highlights are optional figure styling. They do not modify the saved molecule or interactive viewer.

```sh
sh <plugin>/scripts/pdf molecules export --highlights highlights.json --out figs
```

`highlights.json` names one saved molecule and its highlight groups:

```json
{
  "molecule": "product",
  "highlights": [
    {"atom_ids": ["a2", "a3"], "style": "atoms", "color": "teal"}
  ]
}
```

Use existing atom IDs from `inspect_molecule`; these are identifiers, not printed atom numbers.

- `atoms` (default): filled circles at selected visible atoms, including disconnected groups.
- `connected`: circles joined along bonds between selected atoms. Disconnected fragments stay separate.
- `ring`: fill one simple ring. Select all its atoms in any order; fused unions, incomplete rings, and crossing depictions are rejected. Use separate groups for individual rings, or `connected` for other substructures.

Colours: `teal` (default, #0F766E at 30%), `blue` (#277DA8 at 30%), `gold` (#E4A11B at 38%), and `violet` (#8B63B8 at 30%). Each group can use a different colour. Overlapping groups blend in the listed order; shapes within one group share a single opacity. Outlined halos are not used.

The export preserves the saved geometry and stereochemical bonds, draws highlights behind the structure, and expands the crop to include them. Hidden hydrogen atoms cannot be highlighted separately; select their visible parent atom. The exporter writes `<molecule>.svg` and `<molecule>.highlights.json` with resolved styles and molecule/SVG hashes. Re-exporting without highlights produces the ordinary depiction; a previous highlight manifest is not current unless its SVG hash matches.

Shared colours identify a chosen group; they do not establish chemical equivalence or resolve an ambiguous shift assignment. Explain the grouping in the caption when needed.

## Atom numbering

Use `--number-atoms` for automatic carbon numbering in title teal and Inter Semibold. Numbers follow saved atom order, not conventional chemical numbering. For assignment labels or placement adjustments, use `--numbering labels.json` with `{"molecule":"product","labels":{"a2":"1","a3":"2"},"offsets_mm":{"a3":[1,-0.5]}}`. Omit `labels` to number all visible carbons. Offsets move labels right/down at the printed size; negative values move left/up. Inspect the figure and adjust only labels that clash. Numbering changes PDF figures only.
