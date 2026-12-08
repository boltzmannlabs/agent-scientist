---
name: clinical-analysis-dataset-qc
description: "Review supplied clinical analysis datasets for traceability, populations, and endpoint consistency."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/clinical-research
    tags: [science, clinical-research]
  upstream:
    url: https://github.com/RConsortium/pharma-skills
    revision: 734a7237e2f1030e0a13af34ffaacc5823793fa5
---

# Clinical Analysis Dataset Qc

## Workflow

1. Identify dataset and specification versions, key subjects and visits, and expected populations. Use approved, appropriately de-identified fixtures for examples.
2. Reconcile populations and identifiers against the source tables. Check endpoint definitions, censoring, derivations, and missingness against the analysis specification.
3. Record checks as pass, discrepancy, or pending evidence. Preserve the source data and separate dataset review from statistical inference.

Retain lineage across source domains when integrating dataset evidence. Check analysis-population denominators before reconciling downstream tables.

## Deliverable

Deliver a discrepancy table keyed to the specification and a record of derivations that could or could not be traced.

## Sources

- [RConsortium/pharma-skills](https://github.com/RConsortium/pharma-skills/blob/734a7237e2f1030e0a13af34ffaacc5823793fa5/admiral/admiral-adsl/SKILL.md)
- [RConsortium/pharma-skills](https://github.com/RConsortium/pharma-skills/blob/734a7237e2f1030e0a13af34ffaacc5823793fa5/admiral/admiral-adtte/SKILL.md)
- [ToolUniverse clinical-data-integration](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-clinical-data-integration/SKILL.md)
