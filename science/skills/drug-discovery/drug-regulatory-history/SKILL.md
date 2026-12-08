---
name: drug-regulatory-history
description: "Build a sourced chronology of public drug regulatory decisions by jurisdiction."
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

# Drug Regulatory History

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `OpenFDA_search_drug_approvals`, `OpenFDA_get_approval_history` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Resolve active ingredient, formulation, sponsor if relevant, and regulator. Identify the decision or document types requested.
2. Verify dates and statuses against regulator records. Record indication scope, pathway and amendments if reported, and jurisdiction for each event.
3. Distinguish regulator decisions from submitted applications, press references, and trial milestones. Route adverse-event evidence to drug-safety-evidence-review.

## Deliverable

Return a sourced event timeline with authority, action, date, scope, and unresolved record gaps.

## Sources

- [ToolUniverse drug-regulatory](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-drug-regulatory/SKILL.md)
