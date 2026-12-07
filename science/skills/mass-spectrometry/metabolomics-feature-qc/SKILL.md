---
name: metabolomics-feature-qc
description: "Review supplied LC-MS feature tables and metabolite annotation confidence."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/mass-spectrometry
    tags: [science, mass-spectrometry]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Metabolomics Feature Qc

## Workflow

1. Validate feature IDs, mass and retention-time units, polarity, sample classes, pooled controls, and blanks. Identify whether raw peaks have already been aligned.
2. Review blank signal, missingness, drift, control repeatability, and batch effects before interpretation. Preserve original values and the reasoning for each proposed filter.
3. Distinguish a putative database match from confirmation with a reference standard. Route spectral comparisons to the existing MatchMS skill.

Use only documented metabolite identifiers for pathway mapping. Keep candidate identities and ambiguous isomers visible and retain the mapping source alongside each result.

Require canonical sample and feature keys when joining processed metabolomics exports, and record the data stage attached to each file.

## Deliverable

Deliver a feature QC report and annotated confidence table with flags for suspected artifacts and unconfirmed identifications.

## Sources

- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-metabolomics-analysis/SKILL.md)
- [GPTomics/bioSkills](https://github.com/GPTomics/bioSkills/blob/d91ed3d563019e649dc854c56ccd62551359488a/metabolomics/xcms-preprocessing/SKILL.md)
- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-lipidomics/SKILL.md)
- [ToolUniverse metabolomics-pathway](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-metabolomics-pathway/SKILL.md)
- [ToolUniverse metabolomics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-metabolomics/SKILL.md)
