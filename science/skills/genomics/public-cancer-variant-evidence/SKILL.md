---
name: public-cancer-variant-evidence
description: "Review published somatic variant interpretations from public oncology research resources."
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

# Public Cancer Variant Evidence

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `civic_search_variants`, `civic_get_variant` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Verify tumor context, genome build, transcript or protein notation, alteration type, and the exact source assertions.
2. Compare evidence levels by publication, cancer subtype, and database release. Keep somatic findings and germline annotations separate.
3. Report research evidence with source attribution. Preserve negative and conflicting findings and their context.

## Deliverable

A variant evidence table with tumor context, source assertion, and limitations.

## Sources

- [ToolUniverse cancer-variant-interpretation](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-cancer-variant-interpretation/SKILL.md)
- [ToolUniverse precision-oncology](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-precision-oncology/SKILL.md)
