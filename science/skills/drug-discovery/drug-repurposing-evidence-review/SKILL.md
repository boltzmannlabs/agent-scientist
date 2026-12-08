---
name: drug-repurposing-evidence-review
description: "Compare public evidence for studied uses of existing drugs in additional indications."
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

# Drug Repurposing Evidence Review

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `ChEMBL_get_molecule`, `search_clinical_trials` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve active ingredient and indication with stable identifiers. Record established use and the proposed indication separately.
2. Group evidence by target hypothesis, observational report, prospective study, registry status, and published results. Link primary records.
3. Separate exploratory evidence from verified findings. Use drug-regulatory-history for decisions and clinical-trial-registry-review for study detail.

## Deliverable

A cited drug–indication evidence map with evidence stage, uncertainty, and gaps.

## Sources

- [ToolUniverse drug-repurposing](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-drug-repurposing/SKILL.md)
- [ToolUniverse kegg-disease-drug](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-kegg-disease-drug/SKILL.md)
