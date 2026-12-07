---
name: model-organism-orthology-review
description: "Review public orthology and phenotype records for established non-pathogenic laboratory models."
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

# Model Organism Orthology Review

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `EnsemblCompara_get_orthologues`, `MGI_search_genes` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Confirm species, gene IDs, assembly or database release, and whether a relationship is one-to-one or many-to-many.
2. Compare reported orthology support and published phenotype metadata. Keep gene, genotype, and strain labels distinct.
3. Explain where paralogy, coverage, or assay context limits cross-species comparison. Cite the original reference record.

## Deliverable

A cross-species reference table with relationship type, evidence, and transfer limitations.

## Sources

- [ToolUniverse model-organism-genetics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-model-organism-genetics/SKILL.md)
- [ToolUniverse comparative-genomics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-comparative-genomics/SKILL.md)
- [ToolUniverse phylogenetics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-phylogenetics/SKILL.md)
