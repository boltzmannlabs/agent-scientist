---
name: drug-target-evidence-review
description: "Review published evidence linking a human therapeutic target to a condition."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/drug-discovery
    tags: [science, drug-discovery]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Drug Target Evidence Review

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `OpenTargets_get_graphql_schema`, `OpenTargets_query_graphql` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve the target and condition to stable identifiers before comparing records. Retain the species, disease definition, and source release.
2. Use enabled read-only knowledge sources for association, human genetics, expression, and published mechanism evidence. Resolve the actual available ToolUniverse operations with discovery and schema inspection.
3. Compare evidence across source types and identify when two aggregators cite the same underlying study. Separate association, direction of effect, and experimental confirmation.

When comparing multiple candidates, show the separate evidence dimensions and gaps. Count shared underlying studies once across databases. Describe the documented mechanism and separate primary-target evidence from secondary associations.

When a source uses human genetic findings to support a target, preserve the association and its limitations alongside the biological rationale. Document conflicting findings and independent validation.

## Deliverable

Deliver a cited target–condition evidence table with source IDs, evidence type, direction if reported, contradictions, and open questions.

## Sources

- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-target-research/SKILL.md)
- [ToolUniverse drug-target-validation](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-drug-target-validation/SKILL.md)
- [ToolUniverse gene-disease-association](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-gene-disease-association/SKILL.md)
- [ToolUniverse drug-mechanism-research](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-drug-mechanism-research/SKILL.md)
- [ToolUniverse gwas-drug-discovery](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-gwas-drug-discovery/SKILL.md)
- [ToolUniverse research workflow reference](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9)
