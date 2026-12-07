---
name: human-regulatory-annotation-review
description: "Compare published human regulatory annotations for a supplied genomic interval."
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

# Human Regulatory Annotation Review

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `ENCODE_search_annotations`, `Ensembl_get_region_features` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Check assembly and interval conventions using genomic-coordinates. Record tissues, cell types, assay type, and source releases.
2. Separate predicted regulatory features from measured overlap and published association. Keep evidence from different biological contexts visible.
3. Document features with uncertain coordinates or conflicting evidence. Route epigenomic sample QC to epigenomics-signal-qc.

## Deliverable

An interval annotation table with identifiers, biological context, evidence type, and cited source records.

## Sources

- [ToolUniverse regulatory-genomics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-regulatory-genomics/SKILL.md)
- [ToolUniverse regulatory-variant-analysis](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-regulatory-variant-analysis/SKILL.md)
