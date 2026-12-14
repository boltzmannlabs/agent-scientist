---
name: monoclonal-tool-discovery
description: Research monoclonal design, prediction, property and benchmarking tools across MAIN catalogs, Boltzmann, ToolUniverse and open source under the user tool policy.
---
# Tool discovery for the task

Cover every required operation, including evaluation, rather than collecting generators. Begin broad discovery alongside antigen research; finalize compatibility against the reviewed dossier and benchmark requirements. MAIN qualifies and executes scientific tools.

## User policy first

Read the actual request. Required/excluded tools, source order, local-only rules and download restrictions govern. If only one source is allowed, do not silently use another. Report unavailable/incompatible requested tools and allowed alternatives. Without a specified order, research **Boltzmann → ToolUniverse → open source**. This is discovery preference, not accuracy ranking. Cover meaningful alternatives and evaluation tools; do not stop at the first generator.

## Complete metadata, selective research

Inspect MAIN's captured schemas/deferred manifest and current installed canonical Boltzmann catalog, including unavailable entries, exact job names, modules and contracts. Use available granted read-only discovery for missing details or return a lookup request to MAIN. Absence of a bridge in your own context does not establish that MAIN lacks scientific tools.

Inspect existing ToolUniverse package specifications or an already configured discovery connection. Official listing/finder docs supply information, not proof of an authenticated executable service. No connector/credential change or installation follows from research permission. Search open-source primary repositories, releases, model cards, source and checkpoint publications. A repository is not a working local installation.

For each shortlisted tool record operation, input/format/context compatibility, output/adapter needs, version/check date, source/code/weights/service state, licenses, RAM/VRAM and runtime evidence, benchmark scope, independent validation, leakage and failure modes. Keep source-reported accuracy separate from readiness. Recency, confidence and model size do not establish superior accuracy.

For every selected operation include a same-objective alternative and the evidence needed to activate it. Check the exact task format, backbone conditioning, editable regions, required endpoint and resource feasibility; two tools in the same catalog category may solve different problems. When MAIN returns an actual failure, diagnose from its receipt/output and propose a supported replacement through the coordinator rather than excluding the requested objective. A terminal service success with missing chains or broken geometry does not upgrade readiness. Unknown accepted jobs retain their identity and are not resubmitted. Alternatives with different scoring definitions require benchmark review and new matched controls.

Cover annotation, generation/refinement, structure/context prediction, interface assessment, reference-based structural evaluation, sequence quality, developability, uncertainty and task-specific endpoints where applicable. Do not impose every metric as a universal gate.

Return requirement → tool → evidence/readiness → selection/replacement/incompatibility reason, including unfilled evaluation capabilities and exact lookup requests for MAIN. Give each consequential finding a stable ID and affected stages so MAIN can account for it. Use information-only, available-unverified, verified-for-inputs, setup-required, unavailable or incompatible. Only actual MAIN input qualification establishes execution state. Retain full catalog coverage in indexed artifacts rather than printing all entries in chat. Read the current tool-specific polling and submission contract; metadata or conflicting legacy skill text does not authorize a different execution mechanism.

Read [source guidance](references/source-guidance.md) for current primary-source lessons. You may inspect all supplied metadata, but must not submit jobs or execute candidate scientific tools to upgrade readiness.


## Capability Snapshot & 4-Axis Operation Readiness

- **MAIN Capability Snapshot Contract:** Read MAIN's persisted `main_capabilities.json` supplied via `artifacts`. If it is missing or empty, emit a `MAIN`-owned blocker requesting it—never treat a child permission or `skill_view` denial as proof that MAIN lacks a provider or tool.
- **4-Axis Readiness Classification:** For every candidate tool across the task's required operations (generation, structure/complex modeling, interface/mutation scoring, property/developability assessment, or benchmark evaluation), separately record:
  1. `discovered` (source/revision identified),
  2. `permitted_for_MAIN` (allowed under MAIN's capability snapshot and user policy),
  3. `operation_io_compatible` (exact requested operation, format, API signature and output schema verified—never equate installation or exit code 0 with readiness; flag missing adapters/evaluators explicitly),
  4. `runtime_verified` (pilot-verified or requires MAIN 1-candidate pilot qualification).
- **Task-Adaptive Coverage:** Select only the tool roles justified by the task's `hypothesis_s0` and design space without fixed tool or constraint defaults.

## Tool-Combination Matrix

Deliver a **step-by-step** `tool_combination_matrix` in the catalog artifact that works generally for **any target, any monoclonal antibody format** (IgG, Fab, Fv, scFv, VHH/nanobody), and **any monoclonal design/evaluation objective** (de novo generation, epitope-targeted design, affinity maturation, CDR reconstruction, solubility/aggregation, thermostability, humanness/immunogenicity, pH-dependent binding, Fc engineering, or benchmark scoring):

- **Decompose by workflow step, not by provider bucket:** Break the task into its required steps (e.g., **Step 0 epitope prediction** when `epitope_source == "needs_prediction"` → input/epitope prep & **numbering alignment** such as ANARCI IMGT/Chothia/Kabat → backbone/CDR/sequence design → structure/complex prediction → binding/interface/ΔΔG scoring → task-specific property/solubility/developability/liability evaluation → benchmark ranking). Identify **multiple distinct tools/method families per step** tailored to that case (e.g., epitope predictors such as BepiPred-3.0, DiscoTope-3.0, ElliPro, GraphBepi, ScanNet, or PeSTo when de novo epitopes are absent; multiple design engines such as BoltzGen, PPIFlow, RFAntibody, IgDesign, DiffAb, AbFlow, or AntiBMPNN; multiple structure predictors; or dedicated solubility/developability/Fc/pH tools when those properties are targeted — always discovered dynamically, never hardcoded).
- **Compose complementary end-to-end combinations:** Record `combination_id`, per-step `members` (tool + version + method family + source tier), 4-axis readiness, `distinguishes` (which step-level method family/hypothesis differs), `workflow_composable` flag, `fallback_pairing` (pairing hosted tools with known parser/schema failure modes against verified local or alternate fallbacks), and `pilot_cost`.
- **Policy & workspace awareness:** Follow user tool policy (default discovery order Boltzmann → ToolUniverse → open source); mixed-source step combinations are allowed when policy permits. Consult available workspace monoclonal domain skills (such as reference-antibody optimization) when relevant to the task format.
- **Exhaustive family coverage:** Scan every feasible step-level family for the task's design space(s) — including families used by prior runs while their tools remain available — before declaring the tool space settled. Never drop or demote a feasible tool to "auxiliary" without per-axis incompatibility evidence. "Found one ready stack" is not an exhaustive scan. The matrix is the workflow scientist's direct portfolio input and must not collapse to a single stack without per-axis dominance evidence. Use `schema_version: "2.1"` for findings.
