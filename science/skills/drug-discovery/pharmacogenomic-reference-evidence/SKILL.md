---
name: pharmacogenomic-reference-evidence
description: "Compare published drug\u2013gene research evidence and references without individual dosing advice."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/drug-discovery
    tags: [science, drug-discovery]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Pharmacogenomic Reference Evidence

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `PharmGKB_search_drugs`, `PharmGKB_search_genes` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve the active drug, human gene, reported allele nomenclature, and the versions of the public sources.
2. Distinguish regulatory labeling, curated association records, and primary study results. Keep population and evidence grade as reported.
3. Document conflicting source statements and preserve original citation links. Keep the output descriptive and at the evidence level.

## Deliverable

A public drug–gene evidence table with source class, evidence grade, and observed limitations.

## Sources

- [ToolUniverse pharmacogenomics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-pharmacogenomics/SKILL.md)
