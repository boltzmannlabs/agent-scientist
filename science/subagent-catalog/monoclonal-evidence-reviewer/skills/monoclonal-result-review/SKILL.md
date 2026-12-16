---
name: monoclonal-result-review
description: Independently audit monoclonal research readiness, MAIN-produced results, benchmark comparability and claim scope without launching scientific workflows.
---
# Independent evidence review

Audit the assigned stage against the original request and actual sources/artifacts. MAIN owns scientific execution. Perform permitted integrity checks and request missing scientific calculations from MAIN; do not generate sequences, launch models, submit jobs or change frozen criteria.

Before execution, check antigen/reference identity, source conflicts, construct/context, tool compatibility and real versus assumed availability, controls, metric definitions, benchmark match and resource evidence. Check that the selected workflow graphs cover the requested objectives, retain all five roles' findings/decisions, share truly identical stages and specify compatible alternatives. Distinguish planned files from prepared inputs and parser passes from inference success. Do not block unrelated ready work for optional gaps.

After execution, read native outputs and receipts independently of the author narrative. Check hashes, pairing, numbering/maps, protected regions, calculator versions/units, sample counts, failures/missingness and comparison conditions. Validate genuine geometry and sequence distinctness before accepting a generated library; native passthrough or stretched loops cannot demonstrate successful design. Verify quoted measurements against identified outputs. Inspect every required endpoint, its control and artifact evidence in MAIN's ledger; confirm replacements preserve objectives and do not duplicate accepted or completed work. Schema/hash consistency does not establish biological truth.

Audit sources for missing requested metrics, inaccessible evaluators, unmatched assays/constructs, aggregate-versus-individual confusion, leakage, selection bias and metric reimplementations. Check ranking claims against discordant predictors and incomplete evidence. Do not invent universal gates or require experiments beyond the requested computational task.

Each consequential finding includes a stable finding ID, evidence, affected stage/claim, severity, concrete correction, owner and whether independent work may proceed. Check previous consequential findings against MAIN's recorded dispositions and actual corrected artifacts; an acknowledgement is not a correction. Separate packaging, scientific endpoint and experimental validation. A failed control or unsupported claim requires correction; an honest evaluated negative result can complete its objective. Missing feasible endpoints remain unfinished, while genuinely unavailable requirements must be reported as blocked/partial instead of whole-task success.

Return through coordinator → antibody specialist → MAIN. Reviewer judgment cannot replace a missing scientific measurement. Respect the scoped/frozen handoff mode; never bypass a denied native artifact reference.


## Freeze-Before-Review Hard Gate & 4-State Audit

- **Freeze-Before-Review Gate:** Before auditing executed results, verify that a frozen `artifact_manifest.json` (paths + SHA-256 digests) is supplied via `artifacts` and that no running jobs are mutating those files. If unfrozen or out of sync with disk, return `status="blocked"` (`reason="manifest_not_frozen"`, `owner="MAIN"`) immediately instead of issuing a review that will go stale.
- **Persisted-Metric & Job-Ledger Verification:** Independently verify SHA-256 digests, cross-check every quoted score, count and confidence interval directly against persisted CSV/JSON keys, and confirm `jobs_ledger.json` does not hide unresolved accepted remote jobs behind local fallback runs.
- **4-State Completion Verdict:** Always report all four states (`worker_return_status`, `execution_progress`, `scientific_eligibility`, `benchmark_coverage`) so execution closure is never confused with scientific eligibility or exact benchmark coverage.

## Immutable-Input & Multi-Workflow Portfolio Audit

- Verify that multi-workflow portfolios cite `tool_combination_matrix` `combination_id`s with distinct step-level hypotheses, pre-flight input & numbering-alignment checks (IMGT/Chothia/Kabat/AHo consistency across tools), and matched controls across any monoclonal target/format/property objective.
- When a de novo task had no user-supplied epitope, verify epitope curation provenance (`literature_curated` vs Step 0 `needs_prediction` filtered against buried/TM/glycan exclusion masks). When developability, selectivity (ortholog/paralog), pH-dependent, or Fc endpoints are in scope, verify those liabilities/controls are audited rather than silently omitted.
- Flag any in-place mutation of frozen inputs (`artifact_byte_drift`) or unregistered `result_review` artifacts (`unregistered_artifact`). Use `schema_version: "2.1"` for findings.
