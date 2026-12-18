# `cells`: an early embryo dividing, as a labelled schematic

The one invented picture the pipeline draws in 3D itself: a glossy ball of cells that divides, the
way the reference films use embryo footage before a mechanism. It is never evidence, so it always
carries a small label reading "Illustrative · schematic cleavage", and it shows no number: counts
such as "sixteen cells after four rounds" come from the ledger and are spoken or shown elsewhere.

## Storyboard

```json
{"kind": "cells", "rounds": 4, "on_words": ["doubles", "again", "third", "sixteen"]}
```

| Key | Meaning |
|---|---|
| `rounds` | division rounds, 1 to 4: one cell becomes 2, 4, 8 or 16 |
| `on_words` | optional: one word of the beat's narration per round; each division starts on its word |
| `label` | optional wording of the corner label; it must contain "illustrative" or "schematic" |

Without `on_words` the rounds are spread evenly over the shot. A division takes 1.9 seconds from one
cell to two settled ones, so the last word should not sit in the final two seconds of the beat.

## The gate rejects

- a `rounds` that is not a whole number from 1 to 4;
- more or fewer `on_words` than rounds;
- a label without "illustrative" or "schematic", or longer than 12 words.

## What the picture does

Each round splits every cell in two along a direction fixed by the cell's own number, so the
lineage is the same on every render and frames can be captured in any order. The children keep
their parent's volume between them and settle against their neighbours; the whole embryo stays the
same size while its cells become more numerous. The group turns slowly and each surface breathes.

## Before you deliver

Check the stills: the label must be readable, the first cell must be on screen from the first
frame, and the last round must have finished before the shot ends.
