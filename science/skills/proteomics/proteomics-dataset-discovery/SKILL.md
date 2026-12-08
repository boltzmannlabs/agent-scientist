---
name: proteomics-dataset-discovery
description: "Find public proteomics study accessions and identify reusable files and metadata."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/proteomics
    tags: [science, proteomics]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Proteomics Dataset Discovery

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `PRIDE_search_proteomics`, `MassIVE_search_datasets` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Set organism, acquisition type, study design, and required file stage before discovery. Confirm each repository accession against its record.
2. Record sample metadata, acquisition and quantification methods, raw and processed file inventory, access conditions, and deposit version.
3. Check whether the study design and required fields support the intended reuse. Hand downloaded quantification tables to proteomics-quantification-qc.

## Deliverable

Return a shortlist with accession, source, assay, available files, and reasons each study fits or does not fit.

## Sources

- [ToolUniverse proteomics-data-retrieval](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-proteomics-data-retrieval/SKILL.md)
