---
name: functional-screen-summary-qc
description: "Review aggregate QC and statistical outputs for published human functional genomics screens."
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

# Functional Screen Summary Qc

## Inputs and dependencies

Provided public study reports or existing gene-level result and QC tables.

## Workflow

1. Verify screen context, sample labels, control definitions, feature identifiers, and reported replication.
2. Review reported coverage, replicate agreement, control separation, missing values, and multiplicity correction.
3. Keep result interpretation at the existing summary level. Distinguish source-reported findings from post hoc hypotheses.

## Deliverable

An audit table of study-level QC and result limitations with the original data source.

## Sources
- [ToolUniverse research workflow reference](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9)
