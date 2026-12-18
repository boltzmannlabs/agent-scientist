# cinema scene pack

The film's opening: a cinematic three.js pass over the real molecule of the run - a protein or
nucleic acid from a PDB/mmCIF file, or a small molecule from the SDF the pipeline wrote for a
SMILES structure. Geometry is built from the actual coordinates; nothing is invented.

## Files (final copies at the pack root, working copies in `skill/`)

- `scenes/cinema.py` - the scene pack: `KINDS = ('cinema',)`, `layers(shot, beat, kit, env)` and
  `check(shot, tag, add, storyboard, claims)`. Installed at `skill/scripts/scenes/cinema.py`.
- `shapes.py` - coordinates to compact JSON: gemmi for `.pdb`/`.ent`/`.cif`/`.mmcif`, RDKit for
  `.sdf`. Installed at `skill/scripts/shapes.py`.
- `three/cinema.js` - the ES-module renderer. Installed at `skill/stage/three/cinema.js`; the
  stage serves it as `/mods/cinema.js` with `three` mapped to `/three/build/three.module.js` and
  `three/addons/` to `/three/examples/jsm/`.
- `bdna.py` / `bdna.pdb` - the parametric B-DNA duplex written by code (test structure only; the
  pack must work on real run files).
- `make_tests.py` - writes the three test storyboards (`t-mol`, `t-prot`, `t-dna`) with silent
  speech wavs; `probe.mjs` / `bench.mjs` boot the stage for DOM checks and timing.
- `stills/mol`, `stills/prot`, `stills/dna` - rendered frames: small molecule (pearl, dusk),
  protein (slate, ice), the DNA duplex (pearl, ice).

## What the geometry holds

Proteins/nucleic acids: one smoothed backbone tube per chain (CA atoms, or P for nucleic acids),
decimated to at most 600 control points, with an organic radius along it; non-water hetero groups
as instanced spheres with bond cylinders (bond order perceived by distance, double bonds drawn as
two thinner cylinders); nucleic sugar-and-base sticks; `focus` residues as lit sticks.
Small molecules: every heavy atom a sphere, every bond a cylinder with its order drawn.
The JSON stays small (the tests: 0.4-47 KB).

## Storyboard schema

```json
{"kind": "cinema", "structure": "fab", "look": "pearl", "focus": ["A/58", "A/61"],
 "camera": [[0, {"angle": -30, "zoom": 1.0, "slide": 0}],
            [1, {"angle": 20, "zoom": 1.25, "slide": 0.2}]]}
```

- `structure` names an entry of `storyboard.structures` - either `{"file": "x.pdb"}` or a SMILES
  structure `{"smiles": "CC(=O)Nc1ccc(O)cc1"}` (the pipeline writes `chem/<ref>.sdf`; the pack
  reads that SDF).
- `look` is one of `pearl` (ivory and gold burst), `ice` (icy blue with white sparkles), `dusk`
  (warm rose and violet), `slate` (neutral grey and blue, for proteins).
- `focus` lists residues as `"chain/number"`; their side chains are drawn as lit sticks and the
  camera can dolly toward them with `slide`.
- `camera` keys take seconds, or a fraction of the shot when 1 or less, with `angle` in degrees
  (orbit around the molecule), `zoom` (larger is closer) and `slide` (dolly toward the focus
  centroid). At least two keys are required; the pack adds a default drift so no frame is frozen.
- The layer dict the pack builds: `{'type': 'cinema', 'geometry': ..., 'look': ..., 'camera':
  {'keys': [...]}, 'length': <shot seconds>, 'start': <shot start>, 'width', 'height'}` and the
  shot shows it in slot `hero` (`top` layouts: 88, 250, 1744x600; `lower` layouts put the headline
  at the bottom and the picture above: 480, 96, 1352x836).

## Rendering contract

`window.SciStage.scenes.cinema = { build(def, key), frame(live, layer, t), snapshot(live) }`.
Every frame is a pure function of `t`: one seeded generator (mulberry32) drained at build time,
no `Math.random`, no timers, no `Date`. One WebGL context per cinema layer; nothing is disposed
between frames. On `S.state.cfg.profile === 'cpu'` the same lighting design renders forward with
MeshStandardMaterial and a DOM grain/vignette overlay - no bloom, no depth of field, no
transmission - so a machine without a GPU still gets a moving 3D opening.

## Running the tests

    python skill/scripts/plan.py t-prot/storyboard.json
    python skill/scripts/timing.py t-prot/storyboard.json
    python skill/scripts/sound.py t-prot/storyboard.json
    node skill/stage/stage.mjs t-prot/stage.json out.mp4 --web <ui/web> \
      --browsers <playwright> --ffmpeg <ffmpeg> --no-video --stills 0.5,2.5 --stills-dir stills

Measured on this machine (1352x836 canvas, end-to-end including capture): 130 ms/frame on the GPU
profile, 131 ms/frame on the cpu profile over hardware GL, 804 ms/frame on true software GL
(SwiftShader, `--swift` flag added to the pack's stage.mjs copy); the in-page frame submission
alone is 4.9 ms (GPU) and 11.8 ms (software GL).
