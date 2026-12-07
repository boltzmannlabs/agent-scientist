---
name: human-gwas-evidence-review
description: "Review published human GWAS and PheWAS associations at the study and locus level."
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

# Human Gwas Evidence Review

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `gwas_search_studies`, `gwas_search_associations` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve trait, study release, ancestry description, reference build, and reported variant. Verify allele orientation before comparing effect directions.
2. Capture the reported association, sample size, model, multiple-testing context, and independent replication. Trace duplicated cohorts across sources.
3. Distinguish association, fine-mapped candidates, and functional evidence. Keep Mendelian randomization appraisal in its dedicated skill.

When appraising fine-mapping, record credible-set membership, population and reference panel, and the assumptions behind reported locus-to-gene links.

## Deliverable

Return a study and locus evidence table with units, uncertainty, replication, and population limitations.

## Sources

- [ToolUniverse gwas-study-explorer](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-gwas-study-explorer/SKILL.md)
- [ToolUniverse gwas-snp-interpretation](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-gwas-snp-interpretation/SKILL.md)
- [ToolUniverse phewas](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-phewas/SKILL.md)
- [ToolUniverse gwas-finemapping](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-gwas-finemapping/SKILL.md)
- [ToolUniverse gwas-trait-to-gene](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-gwas-trait-to-gene/SKILL.md)
