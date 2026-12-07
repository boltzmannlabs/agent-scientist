---
name: rare-disease-gene-evidence-review
description: "Review published human gene\u2013condition evidence for rare disease research."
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

# Rare Disease Gene Evidence Review

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `ClinGen_search_gene_validity`, `Orphanet_get_genes` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve the human gene and disorder to stable identifiers and distinguish umbrella conditions from molecular subtypes.
2. Record inheritance annotations and the source of each published association. Check when multiple aggregators share the same evidence.
3. Distinguish published gene-level validity from case evidence. Route individual variant record comparisons to human-variant-evidence-review.

## Deliverable

A cited gene–condition table with evidence grades as reported, inheritance context, and unresolved discrepancies.

## Sources

- [ToolUniverse rare-disease-genomics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-rare-disease-genomics/SKILL.md)
