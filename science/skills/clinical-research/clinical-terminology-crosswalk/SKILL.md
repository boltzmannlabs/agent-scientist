---
name: clinical-terminology-crosswalk
description: "Map documented research concepts between named clinical vocabularies."
version: 1.1.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/clinical-research
    tags: [science, clinical-research]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Clinical Terminology Crosswalk

## ToolUniverse lookup

Use enabled `RxTerms_search_drugs` for drug terminology and `HealthConditions_search` for condition labels. For a named ontology, use `ols_search_terms` to find candidates, `ols_get_term_info` to verify the selected ID, and `ols_get_term_xrefs` to retrieve published cross-references. Inspect each available schema before calling it. If a required tool is missing, report the missing capability or use an approved source when the task permits it.

## Workflow

1. Record the original term and requested terminology systems, versions, and use case. Verify any input codes.
2. Record whether mappings come from an authoritative crosswalk or text similarity. Distinguish exact mappings from broader, narrower, ambiguous, and unmapped concepts.
3. Keep retired and replacement codes traceable and preserve alternatives for review. Avoid assigning codes to individual patients.
4. For an ontology lookup, verify the defining ontology and check whether the term is obsolete. Record the term ID and the published relationship when available. A synonym or cross-reference alone does not establish semantic equivalence.

## Deliverable

Return a versioned concept mapping table with relationship type, source, and ambiguity notes.

## Sources

- [ToolUniverse clinical-terminology-lookup](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-clinical-terminology-lookup/SKILL.md)
- [DeepMind EMBL-EBI Ontology Lookup Service](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/embl_ebi_ols/SKILL.md)
