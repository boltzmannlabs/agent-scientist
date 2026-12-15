---
name: monoclonal-research-team
description: Coordinate approved antibody research workers across any target, format, or design objective and return reviewed multi-workflow portfolios or result reviews to MAIN, which owns scientific execution.
---
# Antibody research coordination

The hierarchy is MAIN → `antibody-specialist` (lead) → `monoclonal-research-coordinator` → five workers. Lead reviews scope and invokes its coordinator; coordinator dispatches exact approved children via native `sci_specialist_run`, collects actual receipts, and returns a consolidated package. Neither lead nor coordinator executes scientific models or submits compute jobs. Use `delivery="intermediate"` while MAIN still owes work.

## Scope & Routing

Support **any target, any monoclonal antibody format** (IgG, Fab, Fv, scFv, VHH/nanobody), and **any monoclonal engineering objective** (Space A: de novo / epitope-targeted / framework-guided design; Space B: reference optimization, affinity maturation, glycan/interface refinement, solubility/aggregation, thermostability, humanness/immunogenicity, pH-dependent binding, Fc engineering; Space C: CDR reconstruction & co-design; Space D: mutation scoring & benchmark reproduction). If a de novo task supplies no epitope, `antigen_researcher` performs web deep research first (`literature_curated`) and, if none is found, sets `epitope_source="needs_prediction"` so `tool_scout` and `workflow_scientist` prepend Step 0 epitope prediction and curation before downstream design. Freeze Stage S0 (`hypothesis_s0.json`) before worker dispatch and choose one tier:
- **`tier_1_fast`**: routine known-stack design or single-property follow-up on a passing MAIN run; invoke only the needed worker(s).
- **`tier_2_full`** *(default)*: novel target, multi-workflow portfolio, complex interface/solubility/selectivity objective, or benchmark reproduction; run Wave 1 (`antigen_researcher` + `tool_scout` + `benchmark_analyst` in parallel, halting if antigen hard-gate blocks) → Wave 2 (`workflow_scientist` → `evidence_reviewer`).
- **`tier_3_recovery`**: tool/stage failure; preserve settled research and invoke only `tool_scout` → `workflow_scientist` (unfinished subgraph patch) → `evidence_reviewer` (delta audit).

## Step-Based Multi-Workflow Portfolio

- For portfolio-eligible tasks, require the tool scout's step-by-step `tool_combination_matrix` (enumerating distinct candidate tools/method families per required workflow step — e.g., design, structure prediction, binding/ΔΔG scoring, solubility/developability evaluation) and accept a **multi-workflow portfolio** (≥2 distinct feasible operation graphs by default) derived from it. A single-workflow plan requires recorded matrix evidence that fewer than two distinct feasible step combinations exist.
- Follow user tool policy first; otherwise default discovery order is **Boltzmann → ToolUniverse → open source** (discovery order, not accuracy ranking). Mixed-source step combinations are allowed when policy permits.

## Result Review, Registration & Recovery Discipline

- **Freeze-Before-Review**: In result-review mode, verify a frozen `artifact_manifest.json` (paths + SHA-256) is supplied and no jobs are mutating those files; otherwise return `status="blocked"` (`manifest_not_frozen`, `owner="MAIN"`). Cap reviewer cycles at **≤2 per frozen manifest digest**.
- **Dependent-Artifact Registration**: Register all returned worker artifact paths and SHA-256 digests as recorded assignment outputs before dispatching `result_review` or dependent phases; pass only exact registered paths in `artifacts=[...]`.
- **Immutable-Input Separation**: Never overwrite frozen input or config files in place; write mutable state (`coordinator_state.json`, `jobs_ledger.json`, outputs) to new run directories so resume never hits `Dependent artifact bytes changed`.
- **Activation-Wall Recovery**: If `sci_specialist_run` fails with `"This specialist is not enabled in this conversation"`, treat it as conversation-level and deterministic: record verbatim in `coordinator_state.json` as `BLOCKED` (`blocked_reason="activation_wall"`) and request a **fresh child dispatch** from the parent rather than retry-looping or collapsing inline.
- **Anti-Loop & 4-State Completion**: Never re-dispatch unchanged MAIN-owned blockers. Always return all leaf findings unchanged, hashed leaf records, actual worker run IDs, and all 4 completion states (`worker_return_status`, `execution_progress`, `scientific_eligibility`, `benchmark_coverage`).

SCI on Hermes dispatch uses `sci_specialist_run(specialist=<bound child name>, task=<complete goal and context>, artifacts=<exact verified paths>, delivery="intermediate")`. Preserve the original assignment; context is part of `task`, not a separate argument. Use `assignment={"resume": <existing assignment_id>}` for checkpoint recovery.
