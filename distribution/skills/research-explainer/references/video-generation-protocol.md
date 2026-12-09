# Scientific video generation protocol

Use this protocol for a paper, a selected chat workflow, or supplied result files. The chosen scope is the source boundary; do not silently add earlier experiments or rerun jobs.

## 1. Establish the evidence

Write `case_study_manifest.json` and `claims.json` before narration. The manifest must classify one or more modalities: `structural_3d`, `quantitative_tabular`, `comparative_ablation`, and `negative_or_partial_result`. Its `story_spine` must contain `research_question`, an And/But/Therefore summary, and one `traveling_fact`. Every numerical claim, sample count, score or failure mode must have a stable claim ID, label, value, unit, exact source file and epistemic status. Rank evidence by decision relevance, not execution order. Keep raw API details in provenance and translate failures into their scientific impact.

Make a short claim ledger before scripting. For each number, identity, structure, or scientific conclusion, record the exact source file/page/job ID, its units and evidence level (experimental, computational prediction, or illustrative). Verify counts from artifacts rather than from conversation summaries. Check that paired chains share a pair ID before showing them as an assembly. A predicted chain, high pLDDT, or attractive visual does not establish binding or function. When a source is unavailable, omit the claim and explain the gap.

Check that each description of a visual matches its implementation: a coordinate gap is not a low-confidence region; a color legend must correspond to the measured quantity it claims to encode. Treat paper figures and uploaded media as evidence to inspect, not a license to add unverified facts.

## 2. Write for a viewer, then plan shots

Choose one question and one takeaway supported by the evidence. Build a narrative around the question, method, decisive result, meaning, and limits. The sequence may vary with the research; do not force a method slide when the viewer needs a visual example first. Write concise narration in plain language, about 130 spoken words per minute, then time shots from the actual synthesized audio. Avoid turning every paragraph into a text card.

Each scene in protocol v3 must declare `scene_id`, a modality-neutral `purpose`, a six-word headline, 16–24 spoken words, a `visual` layout/component/animation/preset, claim IDs plus exact source paths, `scientific_status`, and `transition`. `hook_and_question` and `caveats_and_next_step` are required; structural, quantitative, comparative, and negative beats are included only when their modality is present. Runtime is `clamp(scene_count * 8.5, 30, 90)` seconds.

Do not hardcode an antibody or paired-fold template. A single structure may use three or four beats; a benchmark may use a chart-led sequence; a failed run may use a negative-finding beat; a mixed run may combine all supported beats. Do not omit a caveat or next step to fit a shorter request; compress narration and combine compatible visuals instead.

## 3. Include purposeful 3D motion

Every new video needs at least one moving 3D shot. When relevant, verified PDB/mmCIF coordinates are available, use them. The `structure` scene renders the schematic backbone, while `motion_3d` can use a separately rendered and verified molecular clip. A camera orbit can show fixed coordinates. Any depiction of physical motion needs evidence that supports it. With no relevant coordinates, use `illustration_3d` to animate two to five verified workflow steps. The renderer labels the diagram `Illustrative 3D`, and the storyboard is its editable source.

Mol* presets must not repeat: `global_secondary_structure`, `plddt_confidence_coloring`, and `region_focus_zoom` provide distinct views. Add chain/residue/model/status overlays. A `dual_panel` scene places the structure and synchronized metric chart together; never pad a compact case study with repeated turntables.

For a `motion_3d` scene, set `video` to the local MP4, `visual_origin` to `coordinate_derived` or `illustrative`, and `visual_intent` to the intended motion. Its source should include the source coordinates or a clear conceptual-art provenance. Inspect the actual clip before composing; a static clip in a video container is not sufficient. If the required 3D asset cannot be made, report the blocker and deliver partial artifacts rather than claiming the video is complete.

## 4. Render and review

Synthesize narration first. Fit scene durations to the resulting WAVs, then render. Review a contact sheet and frames around every scene boundary; play the full MP4 with audio. Check that quantities, chart axes, structure identity, labels, scientific caveats, and spoken words agree with the ledger. Check visible 3D movement, clipping, blank frames, audio dropouts, and caption timing. Repair the storyboard or visuals and render to a new filename. An encoder exit code alone is not a quality review.

Deliver the MP4 with storyboard, source ledger, narration, captions, and editable 3D asset source. State which review checks actually ran and any remaining limitations. This protocol sets an editorial target; it does not claim to reproduce alphaXiv's private production pipeline or guarantee its visual quality.
