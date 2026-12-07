---
name: cell-line-reference-review
description: "Verify human research cell-line identity, provenance, and public annotations."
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

# Cell Line Reference Review

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `cellosaurus_search_cell_lines`, `cellosaurus_get_cell_line_info` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve names and aliases to stable cell-line accessions. Record source, tissue metadata, parent and derivative records, and repository release.
2. Check public authentication or misidentification notices and make discrepancies visible. Separate reference characteristics from results measured in a specific batch.
3. Use dataset accessions for study data instead of deriving experimental results from catalog labels.

## Deliverable

Return a cited identity and provenance crosswalk plus warnings that affect interpretation.

## Sources

- [ToolUniverse cell-line-profiling](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-cell-line-profiling/SKILL.md)
