---
name: public-microbiome-study-qc
description: "Review published microbiome cohort summaries and supplied community-level count tables."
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

# Public Microbiome Study Qc

## Inputs and dependencies

Published community-level summaries or supplied count tables, plus sample metadata.

## Workflow

1. Check sample IDs, controls, analysis stage, and taxonomic reference version for the published cohort or supplied summary.
2. Review compositional effects, sequencing depth, filtering decisions, and batch structure. Separate relative abundance from measured absolute abundance.
3. Document limitations at the community level. Keep the workflow on public research evidence and already derived tables.

## Deliverable

A community-data QC report with cohort context, reporting limitations, and references.

## Sources

- [ToolUniverse microbiome-research](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-microbiome-research/SKILL.md)
- [ToolUniverse metagenomics-analysis](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-metagenomics-analysis/SKILL.md)
