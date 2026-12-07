---
name: clinical-guideline-provenance-review
description: "Verify the source, version, and scope of published clinical guidelines for research."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/clinical-research
    tags: [science, clinical-research]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Clinical Guideline Provenance Review

## Inputs and dependencies

Use the approved data source directly or through the enabled ToolUniverse connector. Discover the available operations and inspect their current schemas before lookup.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `MAGICapp_list_guidelines`, `MAGICapp_get_guideline` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Identify the issuing body, original publication, edition, date, version status, and applicable population and jurisdiction.
2. Trace updates and replacements to primary documents and record how each source labels its evidence.
3. Keep guideline text and research interpretation distinct. Record uncertainty and scope without making individual clinical recommendations.

## Deliverable

A document comparison with authoritative links, edition histories, and unresolved provenance issues.

## Sources

- [ToolUniverse clinical-guidelines](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-clinical-guidelines/SKILL.md)
