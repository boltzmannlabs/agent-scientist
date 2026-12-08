---
name: public-life-science-dataset-discovery
description: "Find public life-science datasets and verify accession, file availability, and reuse terms."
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

# Public Life Science Dataset Discovery

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `biostudies_search`, `ebi_search_domain` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Define data type, organism or population, assay stage, and expected metadata fields before searching named repositories.
2. Verify accession, repository, version, format, sample metadata, file availability, and restrictions. Link the primary record.
3. Use public-expression-dataset-discovery or proteomics-dataset-discovery for those modalities. Keep broad discovery focused on other life-science datasets.

## Deliverable

A source-linked dataset shortlist with eligibility, file inventory, and access conditions.

## Sources

- [ToolUniverse dataset-discovery](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-dataset-discovery/SKILL.md)
- [ToolUniverse bioinformatics-resource-discovery](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-bioinformatics-resource-discovery/SKILL.md)
