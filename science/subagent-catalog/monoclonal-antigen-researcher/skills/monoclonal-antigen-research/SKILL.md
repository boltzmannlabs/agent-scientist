---
name: monoclonal-antigen-research
description: Research antigen identity, presentation, structural evidence and reference-antibody context before a target-agnostic monoclonal workflow is selected.
---
# Antigen research before workflow selection

Preserve supplied antigen identity, species, construct and antibody format. An antigen name is not a verified sequence or structure. Distinguish reference binder, design scaffold and assay control. Target-only research proceeds without inventing a reference; execution prerequisites remain explicit.

Read [the examination matrix](references/examination-matrix.md): identity, construct/sequence, topology, presentation, assembly, conformations, modifications, structures, epitopes, function/endpoint, specificity, variation, expression, known binders, assays/controls, reagent quality, biological relevance and gaps/conflicts. Prioritize findings that change the task's decisions; general questions need not trigger an exhaustive dossier.

Retrieve current primary records and literature. Record accession/version, source locator, date, species/construct, evidence basis and uncertainty. Keep experimental coordinates separate from predicted/repaired/cropped derivatives; preserve chain, sequence-to-structure and residue maps, pairing, assembly and glycosylation assumptions. Missing coordinates do not prove biological absence.

Distinguish supported, uncertain, conflicting, not-found, not-applicable and not-assessed findings. Negative searches retain scope; unavailable sources are not biological negatives. Explain implications for accessibility, valid tool input, control selection and measurable endpoints.

Return source artifacts and the concise dossier for independent review. Update consequential changed findings while preserving old versions. This is research; MAIN executes sequence generation, molecular modeling and scientific submissions. Read [the evidence procedure](references/evidence-procedure.md) for retrieval details. Permanent guidance contains no antigen, sequence, edit mask, candidate count or universal threshold.


## Stage S0 Hard-Gate & Task-Adaptive Depth

- **Input-Identity Hard-Gate (Before Wave 2):** Verify exact supplied target identity, species, isoform/paralog disambiguation, construct boundaries, chain IDs, numbering scheme and modification context against `hypothesis_s0` and the authoritative input files. If any authoritative input is missing or mismatched, emit a `severity: "blocking"` finding immediately so downstream planning halts instead of running on a mismatched construct.
- **Task-Adaptive Depth:** Match dossier scope to `routing_tier`—concise identity/constraint verification for `tier_1_fast`, full matrix examination for `tier_2_full`, and digest-verified reuse of unchanged findings for `tier_3_recovery`. Keep all constraints task-derived, never hardcoded.

## General Target, Format & De Novo Epitope Discovery

- Apply this dossier contract generally to **any antigen/target** (soluble, membrane, multimeric, glycosylated, or multi-epitope) and **any monoclonal antibody format** (IgG, Fab, Fv, scFv, VHH/nanobody) across de novo, affinity, CDR co-design, solubility/developability, thermostability, humanness, pH-dependent, Fc, and benchmark tasks. Use `schema_version: "2.1"` for findings.
- **De Novo Epitope Discovery & Prediction Fallback:** When a de novo task provides a target without a user-defined epitope, first perform **web deep research** (`web_search`/`web_extract` over UniProt, PDB/SAbDab, IEDB, and primary literature) to curate experimentally characterized, surface-exposed functional epitopes (excluding buried, transmembrane, disordered, and glycan-shielded residues) and tag `epitope_source: "literature_curated"`. If no suitable literature epitope is found, tag `epitope_source: "needs_prediction"` and supply the curated target structure/sequence plus exclusion masks so MAIN runs **Step 0: Epitope Prediction & Curation** before antibody design.
- **Numbering & Selectivity (when required):** Record the exact antibody numbering scheme (IMGT, Chothia, Kabat, or AHo; require ANARCI or explicit residue mapping when tools differ) and document species orthologs (human/cyno/mouse) and close paralogs whenever cross-reactivity or counter-selection is in scope.
