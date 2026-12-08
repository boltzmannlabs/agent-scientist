---
name: public-research-funding-discovery
description: "Find public funding records by scientific topic, funder, institution, or reporting year."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/research
    tags: [science, research]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Public Research Funding Discovery

## Inputs and dependencies

An approved public award database such as the NIH RePORTER catalog. Discover and inspect available lookup schemas before querying an enabled connector.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `NIHReporter_search_projects`, `NIHReporter_get_project` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Define funder, scientific area, year range, and award or project unit. Confirm the public source and coverage period.
2. Record award ID, year, mechanism, institution, and reported amount with the source definition. Distinguish project totals and annual records.
3. Deduplicate award records by stable project and year. Flag missing or non-comparable fields instead of estimating them.

## Deliverable

A cited award table with search bounds and any limitations in reported funding coverage.

## Sources

- [ToolUniverse nih-funding-landscape](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-nih-funding-landscape/SKILL.md)
