---
name: glycan-reference-evidence-review
description: "Resolve public glycan identifiers and compare reported structure annotations."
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

# Glycan Reference Evidence Review

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `GlyGen_search_glycans`, `GlyGen_get_glycan` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Record the supplied glycan notation and whether branching, stereochemistry, linkage, or composition is specified.
2. Compare database accessions and source records at the resolution actually supported. Preserve ambiguous structures as separate candidates.
3. Distinguish measured annotations from inferred matches and preserve citations for experimental claims.

## Deliverable

A glycan identifier and evidence crosswalk with unresolved annotation ambiguity.

## Sources

- [ToolUniverse glycobiology](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-glycobiology/SKILL.md)
