---
name: human-immunology-study-discovery
description: "Find public human immunology study records, assay descriptions, and available data."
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

# Human Immunology Study Discovery

## Inputs and dependencies

An approved study catalog or literature database. Dataset-level access may require approval. Discover and inspect available lookup schemas before querying an enabled connector.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `ImmPort_search_studies`, `PubMed_search_articles` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Define population, sample timing, assay class, and the evidence question. Identify public study and publication IDs.
2. Record study design, cohort size, measured outcomes, controls, and available data artifacts from the primary records.
3. Compare sources by study identity and assay context. Route aggregate repertoire metrics to immune-repertoire-summary-qc.

## Deliverable

A cited study shortlist with public access conditions and assay or population limitations.

## Sources
- [ToolUniverse research workflow reference](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9)
