# Docking scene pack — `interaction_map` and `pose_scores`

A scene pack for the protocol-2 research-explainer video pipeline. It draws the 2D picture of how
a ligand touches a protein, in the style of the contact diagrams papers use (LigPlot+ /
Discovery Studio), drawn by code and on the stage's dark look: thin lines, small quiet labels,
most of the frame empty.

- Python half: `scenes/docking.py` (installed as `skill/scripts/scenes/docking.py`)
- Page half: `scenes/docking.js` (installed as `skill/stage/scenes/docking.js`, a classic script
  that `stage.mjs` loads after `stage.js` and registers as `window.SciStage.scenes.*`)
- Test video: `test/` (`storyboard.json`, `claims.json`, `docking.txt` result text, `poses.csv`,
  `speech/`), rendered output in `stills/` and `test/clip.mp4`.

## `interaction_map`

The ligand's 2D structure (RDKit via `chem.depict`, 560x440 shown at 320 px) sits at the centre
of each panel; the residues it touches stand around it on an ellipse as labelled nodes
(`LEU132.B`, chain dimmer). Contacts:

| kind | drawing |
|---|---|
| `hbond`, `polar`, `salt_bridge` | dashed line in soft blue (a polar contact) |
| `hydrophobic` | thin line plus an arc with spokes — a "hydrophobic fan" — in warm sand |
| *(no kind)* | plain thin grey line |
| `none` | residue shown dimmed with no contact at all (for the residue a ligand misses) |

The docking summary usually does not state contact kinds; a residue whose entry has no `kind`
draws as a plain contact, and the kinds in the test storyboard are chemistry judgement, not
claims in the result file — only the residues themselves are claim-gated.

Ligands sit side by side with a hairline divider, so `aspirin` against `ethanol` reads as one
comparison (shared residues land at the same compass point in both panels). A legend at the
foot explains the line kinds present; the shot's `note` sits at the right of the foot.

### Storyboard schema (shot dict)

```json
{"kind": "interaction_map",
 "ligands": [{"smiles": "CC(=O)Oc1ccccc1C(=O)O", "label": "aspirin",
              "highlight": "<optional SMARTS: accented atoms in the drawing>",
              "residues": [{"name": "LEU132", "chain": "B", "kind": "hydrophobic",
                            "claim": "asp_leu132"}, ...]},
             {"smiles": "CCO", "label": "ethanol", "residues": [...]}],
 "note": "predicted contacts"}
```

- `kind` ∈ {`hbond`, `polar`, `salt_bridge`, `hydrophobic`, `none`}; omitted ⇒ plain contact.
- Every residue's `claim` must exist in the claims ledger and name the residue: its `label` or
  `value` must contain `"LEU132.B"` — nothing is drawn that the result does not state.
- One to three ligands, each with a `label` of at most three words, one to twelve residues.
- Cue targets: `{"on_word": "leucine", "action": "show", "target": "aspirin/LEU132.B"}` — the
  target may also be `LEU132.B`, `aspirin/LEU132` or `LEU132`. A residue named by the beat rises
  in on its word (the picture leads by `LEAD`); residues the beat does not name rise in sequence
  from the shot start (via `kit._cue_or_stagger`). Prefer ligand-qualified targets when both
  ligands touch the same residue: a bare `LEU132` feeds both panels from the first match.
- The layer lands in `slot: 'full'` (x 188, y 250, w 1544, h 610, headline above).

### Motion

Every residue node and contact is a `data-cue` element, so the core stage rises them in on their
cue. Contacts additionally sweep out of the ligand: `frame(live, layer, t)` grows a rotated
`clipPath` rect along the contact line as a pure function of t (cue time from `S.state.cues`),
so the dashed line draws outward and the fan sweeps in with it. No canvas, no state — the same
node clones cleanly for dissolve ghosts, and `snapshot` is unnecessary.

## `pose_scores` (second kind, built after `interaction_map` was done)

Every docked pose of each ligand as one dot on a single score axis: aspirin's cluster sits far
left (tight), ethanol's far right (weak), so the comparison reads at a glance. The best pose
(lowest score) is ringed and labelled `best −3.60`; the range is written under the ligand name;
ticks and an axis caption sit below. Dots rise in sequence, the ring last.

```json
{"kind": "pose_scores",
 "series": [{"label": "aspirin", "poses": ["asp_p0", "asp_p1", "..."]},
            {"label": "ethanol", "poses": ["et_p0", "..."]}],
 "note": "all ten poses, predicted",
 "axis_note": "docking score · lower binds tighter"}
```

Each entry of `poses` is a claim whose numeric `value` is one pose's score, confirmed by its
locator in the poses CSV (`"csv:id=aspirin-0:score"`); the ledger is the only path from the CSV
to the screen.

## Gate rules (`check`)

Rejects: a missing or invalid SMILES; an unknown contact kind; more than three ligands; a
residue appearing twice within a ligand; a missing ligand label; a residue without a claim, a
claim absent from the ledger, or a claim that does not name the residue; series with fewer than
two poses, an over-long label, a missing/non-numeric/duplicated claim. See `NEGATIVE.md` for the
verified rejections.

## Verification (all run)

From `skill/scripts` with the research-video venv (has rdkit): `plan.py`, `timing.py`,
`sound.py` all pass on `test/storyboard.json` (34 spoken words, 34 cues, duration 10.3 s).
Rendered with `stage.mjs` against the distribution `ui/web`: six stills in `stills/`
(0.6 → 5.2 s: the map builds contact by contact; 5.2 s is mid-dissolve into the cards) and
`test/clip.mp4` (0–4 s, with `mix.wav`): 107 ms per frame, 120 frames, GPU profile.

## Two fixes the pack needed in the copied `stage/stage.js` (not in distribution)

The current `distribution` stage.js could not load any page: (1) `stage.util = { esc, ... }`
runs before `const esc` is initialised — a TDZ ReferenceError on every fresh load, so `init`
could never run; (2) `window.SciStage` never exposed `scenes`, so a pack's
`S.scenes.interaction_map = ...` (as the contract and `reference.js` write it) threw
`Cannot set properties of undefined`. Both are fixed in `skill/stage/stage.js` (assignment
moved below the helper definitions; `stage.scenes = S.scenes`). `distribution` was only read
and copied, never edited.

Also worth knowing: `timing.py`'s `master_audio` cannot process exactly-digital-silence WAVs
(loudnorm measures −inf and ffmpeg exits 222), so the silent test speech is written at about
−48 dBFS instead of all-zeros; everything else about it matches the spec (24 kHz mono 16-bit
PCM, 3 s). And with `faster_whisper` installed, silent test WAVs align unpredictably (whisper
hallucinates on silence) — the test cut word for the cards shot is `Next`, which lands
mid-beat under that alignment.
