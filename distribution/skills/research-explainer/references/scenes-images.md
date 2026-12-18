# `image` scene pack — a still illustration that moves

The `image` shot shows illustrative artwork (a DNA helix, a cell, an embryo) in the register of
glossy stock footage: a slow camera move over the still, optional depth parallax, a few soft
particles, a light bloom that breathes, and the small "Illustrative" label the pipeline keeps on
invented artwork. It runs on machines with no GPU: on the `cpu` profile the parallax is skipped and
the particle count is trimmed; the move, bloom and label are unchanged.

## Files (canonical copies live in `skill/`; the top-level mirror is for reading)

- `skill/scripts/scenes/images.py` — plan gate + layer builder (also mirrored at `scenes/images.py`)
- `skill/stage/scenes/images.js` — page renderer (also mirrored at `scenes/images.js`)
- `skill/assets/illustrations/dna-pearl.jpg` (1244x700), `dna-blue.jpg` (480x270) — the two target
  stills (also mirrored at `assets/illustrations/`)
- `test/` — the verification storyboard, claims ledger, fixture speech; `test/gpu.mp4`,
  `test/cpu.mp4` — 4 s renders of both profiles
- `stills/` (gpu profile), `stills-cpu/` (cpu profile)

`stage.js`, `stage.mjs`, `stage.css` in `skill/stage/` are the distribution's stage engine (the
scene-pack build with both load-order fixes); `stage/scenes/reference.js` carries a one-line
registration fix matching them. Nothing under `distribution/` was modified.

## Storyboard schema

```json
{"kind": "image", "file": "dna-pearl.jpg",
 "move": {"from": [0.5, 0.5, 1.0], "to": [0.55, 0.47, 1.15]},
 "parallax": true, "particles": 36, "light": [0.62, 0.3], "label": "Illustrative"}
```

- `file` — a plain name in `<skill>/assets/illustrations/` (no slashes; served to the page at
  `/assets/illustrations/<name>`), or an absolute path, which is embedded into `stage.json` as a
  data URL (capped at 16 MB).
- `move` — the camera's centre (fractions of the picture) and scale at the shot's start and end;
  the easing is smooth in and out over the whole shot. Scale 1 frames the entire picture; scale 4
  shows the middle quarter of each axis. Centres stay inside the picture (0 to 1 on both axes).
  Omit `move` for a gentle default push.
- `parallax` — `true` (default) to ask for a depth map. When the ONNX model is present the layer
  carries one; without it the layer omits the map and the page performs a flat move.
- `particles` — soft round sprites, 0 to 120 (default 40; the `cpu` profile caps at 14).
- `light` — where the bloom sits, in *picture* fractions, so it stays glued to its point of the
  artwork while the camera moves (default: the picture's brightest spot). Both values may sit
  between -0.25 and 1.25.
- `label` — the small caption in the corner; default `"Illustrative"`. `null` still renders the
  default: the pipeline labels invented artwork, always.

The shot renders into the `hero` slot of its beat's layout (top: 1744x600; lower: 1352x836, the
headline moves to the bottom). The timing half stamps `start`, `len`, `layout`, the picture's
pixel size, the subject box and the depth map into the layer definition, so `frame(live, layer, t)`
is a pure function of `t`.

## How the picture moves

The page draws the picture once, at its own resolution, into an oversized canvas that mirrors the
picture outward past its edges (each bar mirrors its own adjacent edge, so a scale-1 framing in a
wide slot never shows an empty bar and nothing shears at a seam). The camera then samples a window
of that canvas; pixels are resampled once and never blurred.

Parallax is a WebGL fragment shader (raw WebGL1, no three.js needed): every pixel reads its
nearness from the small depth map — the texture mirrors, matching the mirrored filler — and shifts
by `(uv - centre) x (nearness - nearness at the camera focus) x 0.035`, so near parts slide past
far ones as the camera moves. Without WebGL, or on the `cpu` profile, the same window is drawn on
a plain 2D canvas. The bloom is a breathing radial glow projected through the camera; particles
come from a generator seeded once per layer (no `Math.random`); `snapshot()` returns a composite
canvas, so cross-dissolve ghosts carry the current picture.

`build()` hands every picture it loads to a small wrapper around `SciStage.init`, which waits (up
to 8 s, once, during setup — never inside `frame`) so stills stay deterministic.

## Depth-model hook

`images.py` looks for an ONNX monocular depth model and, when it finds one, embeds a greyscale
nearness map (bright = near) as a small PNG data URL in the layer:

- `AGSCI_DEPTH_MODEL=<path to .onnx>` names a model explicitly; otherwise the first `*.onnx` in
  `AGSCI_DEPTH_DIR` or `~/.sci/cache/research-video/depth/` is used.
- Present run: Depth Anything V2 Small (ViT-S, 25 M params), ONNX export, downloaded 2026-12-17 to
  `~/.sci/cache/research-video/depth/depth-anything-v2-small.onnx` (99 MB) from
  `https://huggingface.co/onnx-community/depth-anything-v2-small` (file `onnx/model.onnx`).
- Licence: **Apache-2.0** (the model repo states `apache-2.0`; Depth Anything V2 is released under
  the Apache-2.0 licence by its authors).
- Inference runs on `onnxruntime` (CPUExecutionProvider) inside the render environment, input
  518x518, ImageNet-normalised; the output is robustly normalised (1st-99th percentile) and
  resized to 128 px wide.
- Without a model, a runtime, or with `parallax: false`, the layer omits the map and the page
  moves flat. The pack never fails because depth is missing.

## Plan-gate rules (`check`)

A missing file; a file that is not a readable image (or smaller than 64 px on a side); a move
whose start or end scale is outside 1 to 4; a move whose centre leaves the artwork; a move whose
worst frame keeps less than 35% of the artwork visible ("the frame would be left empty"); a move
that crops the picture's centre of interest out of the frame at either end; a malformed or
non-numeric move; a bad `light` (wrong shape, non-numeric, or outside -0.25 to 1.25); `particles`
outside 0-120 or not a whole number; a `label` longer than 24 characters; a non-boolean
`parallax`; a `file` name with a path separator. Verified cases are listed in `NEGATIVE.md`.

## Test fixture note

`test/speech/*.wav` are 24 kHz mono 16-bit PCM fixtures at about -48 dBFS (a very quiet 220 Hz
tone), not pure digital silence: timing.py's two-pass loudnorm cannot normalise all-zero audio,
and a silent aligner input gives it nothing to work with.
