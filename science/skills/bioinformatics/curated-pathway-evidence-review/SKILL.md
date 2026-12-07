---
name: curated-pathway-evidence-review
description: "Compare documented pathway membership and mechanism evidence across curated resources."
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

# Curated Pathway Evidence Review

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `ReactomeContent_search`, `PathwayCommons_get_pathway` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve gene and pathway identifiers, organism, pathway versions, and requested biological context.
2. Separate documented membership and direction from statistical enrichment. Trace shared underlying citations and note differences in source curation.
3. Keep experimental evidence, annotations, and inferred relationships clearly labeled. Use pathway-enrichment for testing a supplied gene set.

For published regulatory or interaction networks, retain direction, provenance, and evidence type for individual edges. Keep model-inferred relationships distinct from curated records.

## Deliverable

Return a pathway crosswalk with linked evidence, context, and conflicting or unsupported annotations.

## Sources

- [ToolUniverse pathway-disease-genetics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-pathway-disease-genetics/SKILL.md)
- [ToolUniverse gene-regulatory-networks](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-gene-regulatory-networks/SKILL.md)
- [ToolUniverse network-pharmacology](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-network-pharmacology/SKILL.md)
- [ToolUniverse systems-biology](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-systems-biology/SKILL.md)
