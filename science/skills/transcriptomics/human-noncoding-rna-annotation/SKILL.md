---
name: human-noncoding-rna-annotation
description: "Reconcile public human noncoding RNA identifiers and published expression annotations."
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

# Human Noncoding Rna Annotation

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `RNAcentral_search`, `RNAcentral_get_xrefs_and_pubs` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Confirm the RNA class, release, gene versus transcript identifiers, and reference species and assembly.
2. Compare locus, annotation status, and tissue or cell expression evidence. Preserve aliases, ambiguous mappings, and database provenance.
3. Separate observed expression from proposed function. Keep the report focused on existing public annotations.

## Deliverable

A cited identifier and expression crosswalk with context and uncertainty.

## Sources

- [ToolUniverse noncoding-rna](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-noncoding-rna/SKILL.md)
