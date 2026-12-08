---
name: epigenomics-signal-qc
description: "Audit provided human chromatin-accessibility or histone-mark profiles before comparison."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/genomics
    tags: [science, genomics]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Epigenomics Signal Qc

## Workflow

1. Identify assay type, mark, organism assembly, and processing stage. Verify matching coordinates, consistent controls, and intended replicate structure.
2. Read supplied quality metrics and compare like stages across samples. Review library complexity and enrichment, track scaling, and reproducibility of reported peaks.
3. Record failed or missing QC separately from biological differences. Use genomic-coordinates for coordinate conversion and existing statistics skills for inference.

## Deliverable

Return a sample QC table with inputs, assay-specific observations, and analysis exclusions for review.

## Sources

- [ToolUniverse epigenomics-chromatin](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-epigenomics-chromatin/SKILL.md)
- [ToolUniverse epigenomics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-epigenomics/SKILL.md)
