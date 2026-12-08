---
name: multiomics-cohort-integration-review
description: "Audit the join and comparison of human molecular measurements across omics modalities."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/bioinformatics
    tags: [science, bioinformatics]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Multiomics Cohort Integration Review

## Workflow

1. Define cohort, participant, specimen, and collection time keys. Record modality, platforms and versions, and the preprocessing state of each input.
2. Check join multiplicity, modality coverage, batch, normalization, and missingness. Report dropped records and distinguish matched observations from group-level comparisons.
3. Review whether reported concordance remains after accounting for cohort overlap and modality-specific limitations.

## Deliverable

Return a modality crosswalk, join QC counts, and a scoped assessment of comparable evidence.

## Sources

- [ToolUniverse multi-omics-integration](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-multi-omics-integration/SKILL.md)
- [ToolUniverse multiomic-disease-characterization](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-multiomic-disease-characterization/SKILL.md)
