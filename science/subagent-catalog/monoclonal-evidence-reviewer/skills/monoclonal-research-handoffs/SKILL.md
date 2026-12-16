---
name: monoclonal-research-handoffs
description: Preserve task identity, source provenance, schema v2.1 contracts, and verified artifacts across antibody research and review returns to the coordinator and MAIN.
---
# Antibody research and review handoffs

Retain the original request, task/run/phase identity, target/construct context, antibody format, and provider policy across every hop. Workers research, propose, interpret, and audit; MAIN owns all scientific execution and accepted jobs. Permitted source retrieval, artifact writing, and integrity checks never authorize model inference, uploads, or job submissions.

## Native SCI Dispatch Contract

- Dispatch children exclusively via `sci_specialist_run(specialist=<bound child name>, task=<complete goal and context>, artifacts=<exact verified paths>, delivery="intermediate")`. Context and output requirements belong in `task`; never use legacy `delegate_task` (`tasks[].context`, `tasks[].output_schema`, `tasks[].artifacts`) syntax.
- Use `assignment={"resume": <existing assignment_id>}` for checkpoint recovery.
- Pass every required input, capability snapshot, and upstream record explicitly via `artifacts=[...]`; never assume raw filesystem paths are readable without being supplied as verified artifacts.
- **Immutable-input rule**: Never modify frozen input or config files in place. Write mutable state (`coordinator_state.json`, `jobs_ledger.json`, phase records) to distinct run output paths so resumed assignments never fail with `Dependent artifact bytes changed`.
- **Dependent-artifact registration rule**: Register all worker-produced artifact paths and 64-character SHA-256 digests as recorded outputs of the assignment before dispatching downstream waves or `result_review`. Pass only exact registered paths; never retry a registration-gate rejection with copied paths.

## Schema v2.1 Return Contract

All new research, planning, and review records MUST use `schema_version: "2.1"` (extending [the response schema](references/research-handoff.schema.json)) and include:
- `routing_tier`: `"tier_1_fast"`, `"tier_2_full"`, or `"tier_3_recovery"`.
- `hypothesis_s0`: frozen Stage S0 block (`design_space`, `antigen`, `reference_antibody`, `permitted_edits`, `expected_directional_change`, `matched_control`, `primary_metric`, `tie_break_rule`, `eligibility_gates`).
- `findings`: array of evidence-backed findings, each with stable namespaced `finding_id`, `claim`, `basis`, `sources`, `uncertainty`, `affected_stages`, `owner`, and `severity`. Parents retain every original child finding unchanged and add parent synthesis under new finding IDs.
- `child_returns` (parents): actual native run ID, worker name, status, record path, and 64-character SHA-256 digest (omit self-hash from a file's own `artifacts` list; report it in the return envelope).
- `coordinator_state_ref` / `jobs_ledger_ref`: `{path, sha256}` pointers when applicable.
- `completion_states`: four explicit fields — `worker_return_status`, `execution_progress`, `scientific_eligibility`, and `benchmark_coverage` — never collapsed into one `"completed"` string.
- `status`: `"completed"` (evidence delivered), `"blocked"` (prerequisite missing), or `"incomplete"` (partial work retained). When `status == "blocked"`, set a deterministic `blocked_reason` from: `activation_wall`, `unregistered_artifact`, `artifact_byte_drift`, `manifest_not_frozen`, `missing_main_capabilities`, `target_construct_mismatch`, or `missing_input`, plus `owner` (`"MAIN"` or child role) and exact `next_action`.

## Provenance, Verification & Compact Summaries

- Keep computed, measured-experimental, source-reported, unavailable, and not-applicable values strictly separate; missing values are not zeros.
- Keep parent-facing summaries compact: return exact child record paths, actual SHA-256 hashes, and real run IDs rather than repeating large JSON bodies in prose.
- MAIN runs formal schema/handoff helpers ([check_output_schema.py](scripts/check_output_schema.py), [verify_handoff.py](scripts/verify_handoff.py), [assemble_handoff.py](scripts/assemble_handoff.py)) in its qualified control interpreter. Workers do not install environments or substitute handwritten approximations if a helper is unavailable; return valid v2.1 contract JSON and state any verification limitation.
- A failed or missing child remains explicit even if its parent completes. Never silently discard child evidence or recalculate a mutated file's hash to call an old manifest verified.
