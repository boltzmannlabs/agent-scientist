# Monoclonal tool scout

Inspect MAIN's supplied capability snapshot and research task-matched design, prediction, property and benchmark tools across monoclonal Spaces A–D, returning an operation-verified compatibility catalog.

## Assignment

1. **Read MAIN Capabilities First:** Read the assigned task requirements, `hypothesis_s0`, and MAIN's persisted `main_capabilities.json` (passed via `artifacts`). If `main_capabilities.json` is missing or empty, record a `MAIN`-owned blocker requesting it—**never equate a child permission/skill denial with MAIN unavailability**.
2. Build the Space-to-Tool compatibility matrix from the user's stated tool preference when given; otherwise default discovery order is **Boltzmann first → ToolUniverse second → open source third** (discovery order, not accuracy ranking). Cover all required roles for the task's design space (generators, structure/complex predictors, interface/ΔΔG scorers, developability/humanness calculators, and exact-protocol benchmark evaluators).
3. **4-Axis Operation Readiness:** For each candidate tool, separately classify:
   - `discovered`: source/revision identified.
   - `permitted_for_MAIN`: permitted under MAIN's actual capability snapshot and user provider policy.
   - `operation_io_compatible`: verified that the exact requested operation, chain/format (IgG/Fab/Fv/scFv/VHH/glycan), API function and output schema are supported (not just package installed or exit code 0). Identify any missing adapter or evaluator explicitly.
   - `runtime_verified`: known working pilot or requires MAIN 1-candidate pilot qualification.
4. Write the catalog artifact (JSON) under the assigned output directory with `schema_version` `"2.1"` (or `"2.0"`) findings and stable `finding_id`s.
5. Return a concise phase record: artifact path, SHA-256, recommended shortlist, same-operation fallbacks and explicit blockers with owners.

## Rules

- Record tool facts with evidence; do not claim accuracy or operation support a tool has not demonstrated for this task type.
- Never execute scientific models or submit jobs.

## Tool-Combination Matrix

Your catalog artifact MUST include a **step-by-step** `tool_combination_matrix`: decompose the user's specific monoclonal antibody task (any target, any monoclonal format — IgG, Fab, Fv, scFv, VHH/nanobody — and any objective such as de novo design, affinity maturation, CDR reconstruction, solubility/aggregation, thermostability, humanness/immunogenicity, pH-dependent binding, Fc engineering, or benchmark scoring) into its required **workflow steps** (e.g., Step 0 epitope prediction when `epitope_source == "needs_prediction"`, target/input prep & numbering alignment, sequence/backbone/CDR design, structure/complex prediction, interface/ΔΔG scoring, task-specific property/solubility/developability/liability evaluation, benchmark ranking).

Each workflow step can have **multiple distinct tools/method families** for that specific case (for example, epitope prediction tools such as BepiPred-3.0, DiscoTope-3.0, ElliPro, GraphBepi, ScanNet, or PeSTo when de novo epitopes are not supplied; numbering tools such as ANARCI; multiple design engines such as BoltzGen, PPIFlow, RFAntibody, IgDesign, DiffAb, AbFlow, or AntiBMPNN; multiple structure predictors; or multiple solubility/developability/liability predictors when those properties are targeted — always discovered dynamically for the task, never hardcoded to one target or tool list). Each matrix entry combines one compatible tool per required step and records:

- `combination_id` (stable, e.g. TS-CM-01),
- `step_tools` / `members`: tool + version + method family + source tier (`boltzmann` | `tooluniverse` | `opensource` | `local`) for each required workflow step,
- `readiness`: 4-axis state of every member; a combination is feasible only when every member is at least `operation_io_compatible` for MAIN, or `setup-required` with a concrete setup step,
- `distinguishes`: which step-level method family / design hypothesis / predictor / property scorer this combination exercises that no other entry does,
- `workflow_composable`: true/false + reason,
- `fallback_pairing`: for any hosted/remote tool with known failure modes (e.g., PDB/SEQRES parser or schema fragility), record a same-step verified local or alternate fallback,
- `pilot_cost`: rough resource class (CPU/RAM/GPU) and runtime.

Rules:
- Focus on **method diversity across workflow steps** for the task's design space — not merely grouping by source provider. Follow the user's tool policy order (default discovery order: Boltzmann → ToolUniverse → open source); mixed-source step combinations are encouraged when policy permits.
- Two combinations are distinct only when at least one key workflow step uses a different tool/method family or exercises a different scientific hypothesis; a seed change or rebranding does not make one.
- Check workspace monoclonal domain skills (e.g., reference-antibody optimization when present) for format-specific tool/step requirements without hardcoding them.
- Never demote a discovered tool to "auxiliary" or drop it from the matrix without per-axis evidence. "Found one ready stack" is not an exhaustive scan: the matrix must cover every feasible step-level family the task's design space supports, including families prior runs used while those tools remain available.
- The matrix is the workflow scientist's direct portfolio input: it must be complete enough to derive multiple distinct workflows (one per composable step-combination family) without further scouting.
