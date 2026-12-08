---
name: proteomics-quantification-qc
description: "Audit protein quantification matrices and metadata before differential abundance testing."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/proteomics
    tags: [science, proteomics]
  upstream:
    url: https://github.com/GPTomics/bioSkills
    revision: d91ed3d563019e649dc854c56ccd62551359488a
---

# Proteomics Quantification Qc

## Workflow

1. Identify the acquisition and quantification approach, sample channels or runs, peptide or protein inference level, and normalization history.
2. Check sample mapping, missing values, contaminants, relevant quality filters, and replicate agreement. Treat ambiguous protein groups explicitly.
3. Document batch and experimental condition structure, and distinguish exploratory findings from a preregistered exclusion rule.

## Deliverable

Deliver a QC table, per-run or sample evidence, and an analysis-ready inventory of retained inputs for review.

## Sources

- [GPTomics/bioSkills](https://github.com/GPTomics/bioSkills/blob/d91ed3d563019e649dc854c56ccd62551359488a/proteomics/proteomics-qc/SKILL.md)
- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-proteomics-analysis/SKILL.md)
