---
name: protein-modification-evidence
description: "Review published human protein post-translational modification records."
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

# Protein Modification Evidence

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `iPTMnet_search`, `iPTMnet_get_ptm_sites` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve the reference protein and map reported positions to the stated isoform. Retain both the original position notation and the mapped position.
2. Record the modification, biological context, experimental support, and site localization confidence. Treat ambiguous peptide-to-protein assignments explicitly.
3. Distinguish measured modification sites, inferred annotations, and proposed functional effects. Use protein-reference-record-review for general accession and structure crosswalks.

## Deliverable

Return a site evidence table with isoform, reported position, localization evidence, and links to the original records.

## Sources

- [ToolUniverse protein-modification-analysis](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-protein-modification-analysis/SKILL.md)
