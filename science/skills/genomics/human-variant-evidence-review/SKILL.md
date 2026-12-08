---
name: human-variant-evidence-review
description: "Review public human variant annotations and document evidence disagreements for research."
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

# Human Variant Evidence Review

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `ClinVar_search_variants`, `ClinVar_get_variant_details` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve assembly, transcript version, allele notation, and stable variant identifiers. Keep transcript-dependent consequence terms attached to their source.
2. Compare public classifications, review status, associated condition, and underlying evidence dates. Distinguish population frequencies from clinical significance.
3. Record conflicting submissions and missing evidence. Attribute classifications to the reporting source and keep conclusions at the record level.

Use this workflow for human small-variant records. Route structural variants to public-structural-variant-review and tumor-specific assertions to public-cancer-variant-evidence.

For reported loss-of-function annotations in human clinical records, preserve the transcript or isoform and source evidence for the annotation. Flag conflicting mechanisms as unresolved.

## Deliverable

Return an evidence crosswalk with versioned identifiers and conflicts for qualified review.

## Sources

- [ToolUniverse variant-interpretation](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-variant-interpretation/SKILL.md)
- [ToolUniverse acmg-variant-classification](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-acmg-variant-classification/SKILL.md)
- [ToolUniverse variant-analysis](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-variant-analysis/SKILL.md)
- [ToolUniverse variant-functional-annotation](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-variant-functional-annotation/SKILL.md)
- [ToolUniverse research workflow reference](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9)
