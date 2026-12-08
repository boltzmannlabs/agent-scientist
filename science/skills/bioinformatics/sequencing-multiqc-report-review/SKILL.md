---
name: sequencing-multiqc-report-review
description: "Interpret an existing MultiQC report and trace sample-level sequencing QC findings."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/bioinformatics
    tags: [science, bioinformatics]
  upstream:
    url: https://github.com/ClawBio/ClawBio
    revision: 3edf0a7aaf4bf5dcb4a0b92c0f285c8ae4d00971
---

# Sequencing Multiqc Report Review

## Workflow

1. Inventory expected sample IDs and processing stages. Match report modules to their underlying files and confirm the order of pre- and post-processing reports.
2. Review sample-level observations using assay-appropriate criteria. Separate missing modules from failed metrics, and preserve the original values for unusual samples.
3. Keep conclusions scoped to the provided reports and validate inferred outliers against their underlying logs when available.

## Deliverable

Deliver a sample QC table, source report references, and a short list of observations requiring review.

## Sources

- [ClawBio/ClawBio](https://github.com/ClawBio/ClawBio/blob/3edf0a7aaf4bf5dcb4a0b92c0f285c8ae4d00971/skills/multiqc-reporter/SKILL.md)
- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-fastq-qc/SKILL.md)
