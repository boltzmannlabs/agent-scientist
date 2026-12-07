---
name: human-hla-reference-review
description: "Resolve public human HLA reference allele names and provenance."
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

# Human Hla Reference Review

## Inputs and dependencies

An approved HLA reference source for record lookup. Discover and inspect available lookup schemas before querying an enabled connector.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `IPD_search_hla_alleles`, `IPD_get_hla_allele` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Confirm the requested locus, allele fields, nomenclature release, and whether the record is an allele, group, or serological label.
2. Compare public records for synonyms, retirement or renaming, and typing resolution. Retain the source form of each identifier and its crosswalk.
3. Keep ambiguous mappings visible. Keep the analysis at the public reference-record level.

## Deliverable

An accession and nomenclature table with release, ambiguity notes, and source links.

## Sources
- [ToolUniverse research workflow reference](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9)
