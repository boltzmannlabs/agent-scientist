---
name: immune-repertoire-summary-qc
description: "Review aggregate QC metrics from published human immune-repertoire cohorts."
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

# Immune Repertoire Summary Qc

## Inputs and dependencies

Existing cohort reports or summary tables with de-identified sample IDs and aggregate metrics.

## Workflow

1. Confirm assay type, cohort, sampling time, preprocessing release, and count definitions.
2. Check depth, missingness, controls, batch effects, and the denominator for each reported diversity or abundance statistic.
3. Compare aggregate metrics only across compatible study designs. Preserve exploratory and validation cohorts separately.

## Deliverable

An aggregate QC report with comparable metrics, study context, and unresolved differences.

## Sources
- [ToolUniverse research workflow reference](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9)
