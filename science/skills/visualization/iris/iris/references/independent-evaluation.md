# Independent evaluation

Use this protocol to validate a new figure family, substantial workflow change or proposed publication proof. A repeated build checks reproducibility. An unfamiliar task checks transfer. A person reading the figure checks comprehension. Keep those findings separate.

## Before making the figure

1. Have an independent evaluator select unfamiliar, shareable data and write a realistic request. Prefer a different organism, experiment or table structure. Include a reason to reconsider a standard layout. Set the intended size, source confidence, intended audience and allowed transformations. Document omissions. Use synthetic or appropriately licensed public inputs for distributed tests.
2. Prepare an answer key **before** running the skill. Independently compute the expected IDs, denominators, units, missing records, direction, range, quantity and at least one exception. Identify a plausible incorrect reading and what can distinguish it. Add expected geometry or a biological landmark where useful. Record acceptable alternative designs and what would constitute a fatal error.
3. Separate the brief and raw inputs from the key, author notes and reference outputs. Record hashes and version the skill and environment. Use a new workspace per run. Give the maker only the request, permitted raw artifacts, frozen skill and dependencies. Never include the answer in a file name, figure title or hidden metadata.

## Examine observable behavior

Run the task without coaching. Preserve first outputs, messages, scripts and limitations. Score the actual file at placement. When available, inspect raw PDF or SVG coordinates independently of the renderer. A generated mark table alone cannot show whether the exported point is covered. Verify at least one central result and one counterexample from the source. Test a deliberate wrong edit and confirm the check fails. Where a solution has multiple valid interpretations, report the choice and its implications.

| Dimension | Evidence to inspect |
|---|---|
| Integrity | Units, eligible population, pairing, transformed values, counts, ties, missingness, calibrated lengths, sign and uncertainty |
| Interpretation | Supported comparison, explicit control, alternative explanations and limits on causal claims |
| Illustration | View, contour, anatomical topology, landmark attachment, scaled vs schematic and measured vs hypothetical |
| Design | Reading order, mark visibility, information per view, print size, gray discriminability and accessible text |
| Reuse | Original files intact, adaptable settings, clean rerun, transparent methods, permissions and attribution |

For code intended for reuse, also [test a changed result](proof-review.md#test-a-changed-result) after preserving the first submission. Record exploratory diagnostics separately from the prespecified score.

Use a separate verdict per relevant dimension. A reviewer can mark **verified**, **needs revision**, **failed**, **unassessed** or **not applicable**. Record the source, observation, impact and repair for every failure. A scientific error blocks a release of that figure. Do not average it away. Preserve first-pass results after repairs. Once a case has been exposed or used for tuning it becomes a regression case. Use a newly sealed task to measure future transfer.

## Invite independent readers only with authorization

Prepare one neutral offline sheet per reader. `scripts/reader_test.py` compares two or three pages at matching width and height. Use `--pad-height` for different heights. [Three compositions](art-direction.md) can prepare three. Keep the version key and expected answers away from participants. Use independent subject experts to judge anatomy or analysis. Also ask typical readers to recover the main comparison, one observation, the denominator, an exception and a limit of the evidence. Record before and after caption, whether zoom was needed and any ambiguity. Avoid leading questions. For more readers, assign versions in balanced blocks. Do not let familiarity with the first version influence the next.

Retain de-identified responses and separate automated checks, AI-assisted pilots, author judgments and independent human reviews. Do not claim human validation without actual participants. When readers disagree, locate the source of the error, make a focused revision and repeat with new readers if appropriate. State sample size and limitations. No preflight, rubric or small reading exercise guarantees acceptance by a journal.
