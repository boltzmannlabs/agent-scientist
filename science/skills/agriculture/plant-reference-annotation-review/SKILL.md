---
name: plant-reference-annotation-review
description: "Review public plant gene, orthology, and evidence records for established crops."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/agriculture
    tags: [science, agriculture]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Plant Reference Annotation Review

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `Planteome_search_annotations`, `PlantReactome_search_pathways` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Record crop species, assembly, cultivar or reference, and gene identifiers. Preserve locus and transcript alternatives.
2. Compare public trait annotations and orthology alongside species and evidence context. Distinguish measured associations from inferred transfer between species.
3. Record source release and coordinate limitations. Route cross-species model-organism questions to model-organism-orthology-review.

## Deliverable

A cited plant reference crosswalk with source, evidence, and unresolved identifier conflicts.

## Sources

- [ToolUniverse plant-genomics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-plant-genomics/SKILL.md)
