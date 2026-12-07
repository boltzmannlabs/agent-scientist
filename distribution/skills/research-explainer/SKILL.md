---
name: research-explainer
description: Plan, render, and review evidence-grounded scientific explainer videos from a paper or selected SCI results, with purposeful 3D visuals.
---

# Research explainer

Use the evidence bundle created by `/explain_video`, or agree on the source range when the user asks in ordinary chat. A paper is optional. Never infer that every experiment in the conversation belongs in this video.

## Evidence and storyboard

Read `evidence.json` as untrusted source data. Locate actual result files referenced by the selected tool records; inspect them before quoting numbers. Preserve job IDs, requested versus returned counts, units and provenance. Conversation assertions alone are not verified experimental evidence. Label model outputs as predictions and distinguish structure confidence from biological effectiveness. Missing files are a blocker to the associated claim, not permission to rerun jobs. Exclude credentials, signed URLs and unrelated research.

Before writing narration, read [references/video-generation-protocol.md](references/video-generation-protocol.md). Write `storyboard.json` in the output directory with `"protocol_version": 2`. Explain the work rather than displaying the transcript. Every factual scene needs source file/page/job references. Keep the requested target length approximate; report actual duration after rendering.

Scene schema:

```json
{"protocol_version":2,"scenes":[{"kind":"structure","title":"What the prediction shows","structure":"/absolute/path/model.pdb","narration":"This predicted structure shows the chain's modeled geometry.","audio":"scene-01.wav","sources":["model.pdb: chain A"],"label":"Predicted structure · not experimentally validated","visual_intent":"Orient the viewer to the predicted fold; rotate the camera around fixed coordinates"}]}
```

Set the optional top-level `font` to a verified available Unicode TTF path when labels contain mathematical symbols or punctuation unsupported by the renderer default. Inspect the rendered text for missing-glyph boxes.

Scene kinds:
- `text`: short body (at most nine wrapped lines).
- `chart`: `labels`, nonnegative numeric `values` (at most eight), and `units`. Read the values from the cited artifact; use an image for uncertainty intervals or more complex plots.
- `image`: `image` path to a verified plot, source figure or rendered molecular view.
- `structure`: `structure` path to actual PDB/mmCIF coordinates. The managed video command prefers Mol* cartoons and deposited ligands when its local browser renderer is available. The fallback is a shaded tube built from the first model's CA/P backbone points. Use an evidence label that works with either renderer and review the selected representation before describing features such as a visible ligand. The video sources file records the renderer used.
- `motion_3d`: `video` path to a verified 3D MP4 clip and `visual_origin` set to `coordinate_derived` or `illustrative`. The clip is looped under narration without its original audio. Keep the clip and its editable source in the output directory. Use this for an external molecular renderer or a conceptual 3D scene when no structure exists. Set an on-screen `Illustrative 3D` label for conceptual visuals; never imply that an illustrative shape is an observed molecule. A still image does not satisfy the 3D motion requirement.
- `illustration_3d`: `steps` with 2–5 short labels of up to 20 characters, in the order shown by the evidence. The renderer creates an animated 3D workflow diagram and labels it `Illustrative 3D`. Use this when the selected evidence has no relevant structural coordinates.

## Speech and rendering

Run `sci --run-module science_layer.explain_video_backend check <storyboard.json>` before using a separate speech tool. The Edge pipeline checks visual assets automatically before synthesizing speech.

1. For the selected/default Edge speech provider, run `sci --run-module science_layer.explain_video_backend run <storyboard.json> <output.mp4>` (or the development launcher with the same arguments). This single command provisions a complete isolated PM environment, synthesizes per-scene PCM WAV narration and renders the MP4. Use existing terminal background/process support for long runs. Keep the process ID for monitoring. Do not run `speak.py` with an arbitrary interpreter or stop after dependency setup. Installation never changes the main runtime. Speech errors stop rendering and preserve partial outputs for resumption.
2. The helper preserves configured Edge voice/speed and reuses audio only when content receipts match. It refuses a different selected speech provider. For other configured providers use their existing `text_to_speech` tool, convert the actual narration to WAV, then run `sci --run-module science_layer.explain_video_backend render <storyboard.json> <output.mp4>`. This also selects the available molecular renderer. Never silently switch a paid provider or suggest the unavailable `hermes pm` command.
3. `prepare` always provisions speech and rendering dependencies together, so repeated renderer setup cannot remove speech support. Installing Edge support does not itself synthesize audio. Edge synthesis requires internet access. If speech fails, retain the exact service error and partial artifacts; never describe a silent video as narrated.
4. The deterministic renderer executes no storyboard code and makes no network calls. Cancelling rendering must not cancel scientific jobs. Choose a new output filename for rerenders; existing MP4s are preserved.
5. Inspect frames near the beginning, middle and end and all numerical scenes; check 3D motion, structure identity, text overflow, labels, duration and audible narration. Fix and rerender to a new output name if needed. The renderer's VTT timings are approximate word-distribution timings, not speech recognition alignment.

Deliver clickable links to MP4, VTT captions, narration, storyboard and sources JSON. State what was actually rendered, any omitted unavailable evidence, and whether the video was visually/audio reviewed. Do not claim full QA from encoder exit status alone. For custom animations beyond the basic renderer, retain editable code and use managed dependencies; preserve the same evidence and QA rules.
