# Review a figure as a scientific result

Do the checks that apply to this study. For a critique, lead with the error most likely to change a reader’s conclusion. Identify the panel, the supporting record or measurement, its effect on interpretation, and a concrete repair. When the source is missing, distinguish what can be seen in the file from what still needs evidence.

## Before composing

1. Write the strongest defensible sentence and its most plausible competing interpretation. Name the comparison, unit and scope. A treatment applied to a tank gives independent treatment replication at the tank level even if thousands of cells were measured. Count both levels. Track paired observations, repeated visits, batches, fields, reused controls and exclusions.
2. Record how input IDs map to marks, summaries and panels. Verify join cardinality, duplicate IDs and units before aggregation. Count unique units before and after every filter. Keep unmeasured, below detection, censored, true zero and deliberately excluded values distinct.
3. Choose the most informative check on the claim. Compare strata when pooling might reverse a trend, show the within-subject change for paired data, or compare weighted and unweighted summaries when denominators differ. Label exploratory checks. Keep the intended primary analysis visible and explain discrepancies.
4. Use the simplest layout that exposes the result and that check. Sketch the final width. Name the purpose of every panel. Put the strongest evidence where the reader looks first. Drop decorative art or a second summary that adds no interpretive value.

## Inspect the inference

- Match summaries to the scientific question and distribution. Show effect units, denominators and the null reference. Distinguish SD, SE, confidence, credible and prediction intervals, with level and method. Describe any resampling unit. Use the study’s valid analysis, including dependence or clustering. When it is unavailable, show qualified descriptive results and flag what is needed for inference.
- If reporting tests, identify the comparison, test, sidedness, multiplicity correction and exact values at defensible precision. Explain zero-event groups and undefined estimates. Avoid encoding a tiny effect as important through stars, a cropped bar baseline or a selective range.
- Test the display against a null, an extreme value, an incomplete pair and an exact tie where applicable. Check log and transformed axes, clipping, normalized heatmaps and unequal sampling. Fix scales across matched panels or mark changes conspicuously. Keep groups, symbols, units and reference levels stable across the whole paper.
- Take one ordinary record and one exception from source to final mark and back. Check a derived value independently. For high-consequence summaries recompute all displayed numbers. Compare the rendered positions to **printed** ticks or a scale bar. A correct data frame can still yield a misleading figure.

## Protect primary image evidence

Keep original files, metadata, image IDs and a reproducible processing log. Work on copies. Record field selection, channel, orientation, exposure, crop, display range and calibration. Establish how a representative image relates to the full sample and its quantification. Check for repeated fields, accidental reuse, saturation and selective omission.

Apply justified adjustments consistently to comparable images and document them. Retain uncropped gels or blots with markers, controls and lane identities. Mark every legitimate boundary and explain composites. Keep overlays, masks and annotations separate. Never fill, clone, selectively erase, reconstruct or beautify observed signal. Calibrate a scale bar from the source pixel size and the displayed crop, including any anisotropic resampling. Verify it in each final view. If calibration is unavailable, flag the missing information. See [Nature Portfolio image integrity](https://www.nature.com/nature-portfolio/editorial-policies/image-integrity) and the [journal and AI checks](journals.md).

## Release review

Apply [the first reading and revision checks](proof-review.md). Keep the first interpretation separate from corrections made after consulting the legend. For each consequential discrepancy name the panel, the visible cue, the source result and the fix. Describe who or what performed each review.

- At thumbnail size, name the comparison and trace the reading order. At print size, follow a subject, read an exception and identify the control without color. At high zoom, inspect overlaps, crop boundaries, minus signs, italics, superscripts, line endpoints, leader attachments and marker outlines. Compare the exported figure to its actual placement in the manuscript.
- Draft a standalone caption with a short title and panels in order. Explain units, sampling levels, exact n by group, exclusions, symbols, interval definitions, analysis, assumptions, schematics and relevant disclosures. Write alt text that explains the finding, direction, magnitude and important exception. Provide an accessible table when the exact values matter.
- Deliver the editable source, commands, versions, seeds, final exports, caption, alt text and permitted source data or access route. Keep an internal record of input versions, joins, filters, rights, consent, AI assistance and unresolved checks. Remove private identifiers and hidden data from shared artifacts. Check the title’s [submission instructions](journals.md) and reporting requirements, such as [Nature Portfolio’s standards](https://www.nature.com/nature-portfolio/editorial-policies/reporting-standards).
- Separate **verified**, **needs author or editor review** and **must fix**. Report the specific scope of each check. Leave unresolved scientific questions visible to the user. Never infer author approval from a successful render.
