# Scientific video generation protocol

Use this protocol for a paper, a selected chat workflow, or supplied result files. The chosen scope is the source boundary; do not silently add earlier experiments or rerun jobs.

## 1. Establish the evidence

Make a short claim ledger before scripting. For each number, identity, structure, or scientific conclusion, record the exact source file/page/job ID, its units and evidence level (experimental, computational prediction, or illustrative). Verify counts from artifacts rather than from conversation summaries. Check that paired chains share a pair ID before showing them as an assembly. A predicted chain, high pLDDT, or attractive visual does not establish binding or function. When a source is unavailable, omit the claim and explain the gap.

Check that each description of a visual matches its implementation: a coordinate gap is not a low-confidence region; a color legend must correspond to the measured quantity it claims to encode. Treat paper figures and uploaded media as evidence to inspect, not a license to add unverified facts.

## 2. Write for a viewer, then plan shots

Choose one question and one takeaway supported by the evidence. Build a narrative around the question, method, decisive result, meaning, and limits. The sequence may vary with the research; do not force a method slide when the viewer needs a visual example first. Write concise narration in plain language, about 130 spoken words per minute, then time shots from the actual synthesized audio. Avoid turning every paragraph into a text card.

Each scene in `storyboard.json` needs a specific `visual_intent`: what changes on screen while its words are spoken. Use a chart reveal for a comparison, a camera move for geometry, and a diagram only when it makes a process clearer. Put at most one main idea in a shot. `sources` must identify the evidence for factual content. `label` must distinguish predictions and illustrations where relevant. Keep labels readable at the final resolution.

## 3. Include purposeful 3D motion

Every new video needs at least one moving 3D shot. When relevant, verified PDB/mmCIF coordinates are available, use them. The `structure` scene renders the schematic backbone, while `motion_3d` can use a separately rendered and verified molecular clip. A camera orbit can show fixed coordinates. Any depiction of physical motion needs evidence that supports it. With no relevant coordinates, use `illustration_3d` to animate two to five verified workflow steps. The renderer labels the diagram `Illustrative 3D`, and the storyboard is its editable source.

For a `motion_3d` scene, set `video` to the local MP4, `visual_origin` to `coordinate_derived` or `illustrative`, and `visual_intent` to the intended motion. Its source should include the source coordinates or a clear conceptual-art provenance. Inspect the actual clip before composing; a static clip in a video container is not sufficient. If the required 3D asset cannot be made, report the blocker and deliver partial artifacts rather than claiming the video is complete.

## 4. Render and review

Synthesize narration first. Fit scene durations to the resulting WAVs, then render. Review a contact sheet and frames around every scene boundary; play the full MP4 with audio. Check that quantities, chart axes, structure identity, labels, scientific caveats, and spoken words agree with the ledger. Check visible 3D movement, clipping, blank frames, audio dropouts, and caption timing. Repair the storyboard or visuals and render to a new filename. An encoder exit code alone is not a quality review.

Deliver the MP4 with storyboard, source ledger, narration, captions, and editable 3D asset source. State which review checks actually ran and any remaining limitations. This protocol sets an editorial target; it does not claim to reproduce alphaXiv's private production pipeline or guarantee its visual quality.
