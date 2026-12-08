---
name: spatial-transcriptomics-qc
description: "Review supplied spatial expression matrices, tissue masks, and coordinate metadata."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/transcriptomics
    tags: [science, transcriptomics]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Spatial Transcriptomics Qc

## Workflow

1. Identify assay resolution and coordinate convention. Check spot or cell barcodes against the expression matrix and image metadata, including orientation and scale.
2. Compare spatial coverage, tissue masking, missingness, and summary quality metrics by section or sample. Separate highly localized artifacts from sample-wide issues.
3. Keep mask and threshold decisions in a derived review record. Use existing AnnData and Scanpy guidance for downstream matrix operations.

## Deliverable

Deliver annotated tissue QC plots if requested, a spot or cell coverage table, and a record of proposed exclusions.

## Sources

- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-spatial-omics-analysis/SKILL.md)
- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-spatial-transcriptomics/SKILL.md)
