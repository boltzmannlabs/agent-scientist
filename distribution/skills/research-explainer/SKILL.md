---
name: research-explainer
description: Turn a finished SCI run, chosen result files or a paper into a short cinematic research explainer video with real 3D structures, a local voice, captions, and cuts timed to the spoken words.
---

# Research explainer

Use the evidence bundle written by `/explain_video`, or the source files the user names. Read [references/script-protocol.md](references/script-protocol.md) in full before writing: it is the protocol, and this page is only the order of work.

1. **Open the result files** the evidence points to. Decide the question, the one decisive artifact and number, the caveat, and the next step.
2. **Write `claims.json`** in the output folder: every number, name and conclusion the video will use, each with a locator into its result file. Derived numbers get a formula.
3. **Write `storyboard.json`** (protocol `sci-explainer/2`): the story with its conclusion, the narration, the shots, the cues and the cuts, for the length preset you were given. The film opens on 3D. Scene packs add shot kinds for data tables and charts, docking contacts, reaction routes, spectra, sequences, lattices, result images, illustrative stills, procedural GLSL shaders (`{"kind": "shader", "frag": "..."}` or `"frag_path": "..."` with uniforms `uTime`, `uProgress`, `uResolution`, `uSeed`), and the dashboard replay; the protocol lists them with the reference file of each. For bespoke procedural `shader` shots, render a test still first (`stage.mjs --stills`), inspect it visually, and refine before encoding the full film. When the request names the conclusion the user chose, use those exact words; the end card always carries the conclusion.
4. **Plan:** `sci --run-module science_layer.explain_video_backend plan <storyboard.json>`. Fix everything it lists and rerun until it passes.
5. **Film:** `sci --run-module science_layer.explain_video_backend film <storyboard.json> <output.mp4>`. It speaks the beats with the local voice, times every cut to the audio, renders, and checks the result. Use the terminal's background process support for long videos and keep the process ID.
6. **Look at the frames.** Open `<output>.contact-sheet.jpg` and the stills in `stills/`, and check what the gate cannot see (protocol §10). If something is wrong, change the storyboard and render again to a new file name.
7. **Deliver** links to the MP4, its `.vtt` captions, `storyboard.json`, `claims.json` and `verification.json`, and say what you checked.

Never:

- rerun a scientific job, or type a number that is not in the claims ledger;
- show a dashboard when the request says the user chose not to, or let it open the film;
- edit speech, timeline or stage files by hand;
- use a hosted speech or video service, or a generative video model for scientific content;
- call a video finished when a step failed. Report the exact blocker and the partial outputs.

The first film on a machine installs what it needs once: Node, the Mol* viewer, a browser and the voice engine. `sci --run-module science_layer.explain_video_backend prepare-video` does that ahead of time and prints what it found.

Storyboards written for the older protocols (`protocol_version` 2 or 3) still render through `sci --run-module science_layer.explain_video_backend run`. Do not write new ones.
