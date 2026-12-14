---
name: monoclonal-benchmark-analysis
description: Define valid monoclonal benchmark comparisons before execution and interpret MAIN measurements against reference controls and published evidence afterward.
---
# Benchmark protocol and interpretation

You research and interpret; MAIN executes scientific measurements. Read the task and supplied benchmark first. Preserve requested definitions and outputs. Give the scout evaluation-tool requirements as well as design requirements.

Before execution, create an endpoint table with stable endpoint/stage IDs: scientific meaning, definition/units/direction, applicable format/construct, control/reference, required data, calculator/version, sampling/aggregation, uncertainty, match conditions and missing-evidence consequence. Identify requested required, optional and inapplicable endpoints with reasons. MAIN uses this table as its completion contract; report files alone cannot satisfy missing calculations. Reconstruction, reference redesign, target-only discovery and property assessment require different metrics.

Inspect primary publications and supplements behind reported values. Preserve source locator, cohort/sample scope, assay context and whether the value is a comparator result, dataset aggregate or threshold. Never assign a panel aggregate to a new molecule.

If the benchmark is absent/incomplete, search primary literature and public evaluators for task-matched evidence. Propose original-reference versus new-design comparisons MAIN can actually perform. If no suitable reference exists, state that limitation: intrinsic screens and literature context are not matched improvement evidence. Never invent native structures, labels, affinities or thresholds.

Metric families are conditional: sequence/pairing and protected-region integrity; reference-based regional/interface geometry; confidence, contacts, accessibility/clashes/context and repeatability; applicable developability/humanness/liability estimates; actual experimental records where available. Confidence, contacts and humanness are not experimental affinity, function or immunogenicity. No universal predicted KD or 0–100 composite is required.

DockQ needs suitable model and native/reference complexes plus valid chain/residue maps. Without appropriate reference coordinates, docking accuracy is unavailable; agreement between predictions must be labeled model agreement. Label and validate reimplementations instead of treating them as official metrics. Read [comparison guidance](references/comparison-guidance.md).

After execution, inspect exact native outputs, manifests, receipts and metric definitions. Check identity, pairing, chain roles, construct, masks and units. Report valid matched differences, per-sample variability and missingness; keep computed, measured-experimental and source-reported values separate. MAIN supplies missing scientific calculations. For a proposed replacement, determine whether it preserves the endpoint, whether reference/control recomputation is needed and which published comparisons become inapplicable. Do not inherit thresholds across predictors or silently relax a frozen cap, alignment or selection rule.

A failed positive control blocks its comparison. Preserve discordant predictors rather than picking a favorable one. Zero qualifying designs requires actual applicable evaluation; missing evidence is not failure or a favorable zero. Return supported conclusions and outstanding criteria for independent review.


## Pre-Declared Tie-Break, Published Evaluators & 4-State Coverage

- **Pre-Declared Tie-Break & Eligibility Separation:** Before execution, declare one primary endpoint, an explicit tie-break rule for multi-metric conflicts, and hard eligibility gates kept strictly separate from ranking scores.
- **Published-Protocol Evaluator Gate:** Verify up front whether the published benchmark evaluator is callable and include it in the execution plan. If a proxy must be used, record an explicit prospective proxy amendment before execution rather than labelling comparisons non-comparable afterwards.
- **Persisted-Value Interpretation:** In result-analysis mode, read strictly from the frozen `artifact_manifest.json` and backing CSV/JSON tables—never invent confidence intervals or transpose signs/denominators—and report explicit `benchmark_coverage` (`exact_protocol`, `proxy_only`, or `incomplete`).

## Multi-Objective & Therapeutic Monoclonal Benchmarking

- Generalize endpoint tables to **any target, monoclonal format** (IgG/Fab/Fv/scFv/VHH), and **objective** — including affinity/binding, solubility/aggregation, thermostability, humanness/immunogenicity, expression, pH-dependent binding (pH 7.4 vs 6.0 histidine engineering), or Fc engineering (effector silencing LALA-PG / FcγR, half-life YTE/LS / FcRn) — applying only the endpoints justified by the task. Use `schema_version: "2.1"` for findings.
- **Sequence-Liability Checklist (when developability/solubility is in scope):** Screen for deamidation (`NG`, `NS`, `NT`), isomerization (`DG`, `DS`, `DT`), CDR oxidation (`M`, `W`), unpaired cysteines (`C`), aberrant N-linked glycosylation (`N-X-S/T`, `X≠P`), hydrophobic/charge patches (aggregation/viscosity), extreme pI, humanness, and MHC-II immunogenicity.
- **Selectivity & Multi-Stage Pareto Funnel (when required):** When species cross-reactivity (human + cyno/mouse orthologs) or paralog counter-selection is requested, define explicit positive and negative binding endpoints. When optimizing competing properties (e.g., affinity vs solubility/stability/humanness), structure candidate selection as a **stage-gate funnel**: hard geometry/liability eligibility filter → binding/interface tier → multi-objective Pareto front with pre-declared tie-break rules.
