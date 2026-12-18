# `pose`: a ligand inside its pocket, in 3D

The docked or crystal ligand drawn where it sits, the way a paper's figure reads it: the receptor as
a Mol* cartoon, the ligand as ball-and-stick, and a dashed contact line from the ligand to every
residue it touches. Each residue lights on the word that names it, in Mol* itself and on the line at
the same time. The coordinates come from one file; the contacts come from the claims ledger.

## Storyboard

```json
{"kind": "pose",
 "complex": "1m17.pdb",
 "ligand": {"label": "erlotinib", "chain": "A", "residue": "AQ4"},
 "contacts": [{"name": "MET769", "chain": "A", "claim": "contact_met769"},
              {"name": "THR766", "chain": "A", "claim": "contact_thr766"}],
 "camera": [[0, {"angle": -20, "zoom": 4.2, "slide": 1}], [1, {"angle": 12, "zoom": 4.8, "slide": 1}]],
 "note": "crystal contacts within 4 A"}
```

| Key | Meaning |
|---|---|
| `complex` | the PDB or mmCIF file that holds both the receptor and the ligand: a path relative to the storyboard, or absolute |
| `ligand.label` | the ligand's name on screen and as a cue target: at most three words |
| `ligand.chain`, `ligand.residue` | where the ligand is in that file: the chain and its residue name (`"AQ4"`), or a SMILES the gate matches against one residue of the chain |
| `contacts` | one entry per residue: `name` is the three-letter code and number, `chain` its chain, `claim` the ledger entry that states the contact |
| `camera` | keys `[time, {"angle", "zoom", "slide"}]`: `angle` in degrees, `zoom` a multiple of the default framing, `slide` 1 puts the target on the named focus |
| `focus` | optional: `ligand` (the default) or `pocket` (the centre of the named contacts) |
| `note` | optional footnote at the lower right, for example the distance cut-off |

A time of 1 or less in `camera` is a fraction of the shot. The first and last key must differ (8
degrees of angle or 5 percent of zoom), as in every structure shot.

## The gate rejects

- a missing or unreadable `complex`, or one that is not a coordinate file;
- a ligand chain or residue that is not in the file;
- a contact that is not in the complex, that appears twice, or that has no atom within 6 Å of the
  ligand (a typed residue number cannot pass);
- a contact without a claim, or whose claim does not name it (`"MET769.A"` in the claim's label or
  value): nothing is drawn that the result does not state;
- more than eight contacts: past eight the pocket stops being legible;
- a ligand given as a SMILES that the narration then reads out;
- a camera that does not move.

## What the picture does

- The shot opens on the pocket: the camera target is the ligand's centre, and `slide` moves it.
- A contact line sweeps out from the ligand to its residue on the contact's word. Name the word with
  a `show` cue whose target is `"<ligand label>/<NAME><number>.<chain>"`; without one the contacts
  come in sequence, half a second apart, from the start of the shot.
- The residue takes a warm colour in the cartoon at the same word and keeps it: residues accumulate
  in the order they are spoken, whatever order the storyboard lists them in.
- Labels are pushed apart deterministically and never leave the frame.
- One Mol* viewer serves the whole complex. A second `pose` shot on the same file reuses it.

## Before you deliver

Look at the stills: the ligand must be visible with room around it, each label must sit next to its
own line's end, and the lit residues must be the ones the voice names.
