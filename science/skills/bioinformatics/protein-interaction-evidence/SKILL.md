---
name: protein-interaction-evidence
description: "Compare published human protein interaction records and supporting experiments."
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

# Protein Interaction Evidence

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `STRING_get_interaction_partners`, `ReactomeInteractors_get_protein_interactors` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve the human protein identifiers and isoforms, and confirm whether the question concerns physical association, a complex, or functional linkage.
2. Keep reported assay, source publication, experimental context, and database release with each edge. Trace overlapping databases to their original evidence.
3. Keep computational associations and co-expression annotations distinct from measured interaction evidence. Route protein identity and structure mapping to protein-reference-record-review.

## Deliverable

Return an interaction evidence table with identifiers, edge types, evidence levels, citations, and unresolved conflicts.

## Sources

- [ToolUniverse protein-interactions](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-protein-interactions/SKILL.md)
