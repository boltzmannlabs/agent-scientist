---
name: public-brain-atlas-evidence
description: "Compare public human brain atlas annotations and published regional expression evidence."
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

# Public Brain Atlas Evidence

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `AllenBrain_search_structures`, `AllenBrain_get_structure` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve atlas version, region ontology, coordinates if reported, and specimen or study context.
2. Compare matching regions and measurement types. Separate imaging meta-analysis, expression, and anatomy as evidence streams.
3. Record where coordinate spaces or sampling coverage prevent direct comparison. Keep analysis at a research-cohort or atlas level.

## Deliverable

A cited atlas crosswalk with region definitions, coverage, and limitations.

## Sources

- [ToolUniverse neuroscience](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-neuroscience/SKILL.md)
- [ToolUniverse neurosynth-meta-analysis](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-neurosynth-meta-analysis/SKILL.md)
