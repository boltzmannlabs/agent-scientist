---
name: public-expression-dataset-discovery
description: "Find public human expression studies with usable sample metadata and processed data."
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

# Public Expression Dataset Discovery

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `geo_search_datasets`, `biostudies_search` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Define disease or tissue context, assay modality, and required sample groups. Verify study and sample accessions and their archive links.
2. Inspect sample annotations, processing state, platform, reference, and availability of raw counts or other requested matrices. Record access restrictions.
3. Check group sizes and sample metadata before proposing reuse. Route count-matrix QC to bulk-rna-count-qc and spatial data QC to spatial-transcriptomics-qc.

## Deliverable

Return a cited study shortlist and file-level accessibility and reuse notes.

## Sources

- [ToolUniverse expression-data-retrieval](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-expression-data-retrieval/SKILL.md)
