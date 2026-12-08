---
name: population-genetics-reference-review
description: "Compare public aggregate human allele frequencies across reference panels."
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

# Population Genetics Reference Review

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `dbsnp_get_frequencies`, `EnsemblVar_get_population_frequencies` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Confirm reference build, variant identity, alleles, and panel release before comparing frequencies.
2. Retain allele counts, denominators, panel definitions, missingness, and uncertainty when reported.
3. Distinguish absence of evidence from a reported zero count. Keep results at the reference population or study level.

## Deliverable

A cited panel comparison with resolved allele orientation, sample descriptors, and limitations.

## Sources

- [ToolUniverse population-genetics-1000genomes](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-population-genetics-1000genomes/SKILL.md)
- [ToolUniverse population-genetics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-population-genetics/SKILL.md)
