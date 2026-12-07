---
name: published-solution-property-review
description: "Compare published physical-property measurements for common research solvents and solutions."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/chemistry
    tags: [science, chemistry]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Published Solution Property Review

## Inputs and dependencies

Provided published property tables or reference records for ordinary research solutions.

## Workflow

1. Resolve solution composition, concentration basis, physical state, temperature, pressure, and reported units.
2. Preserve measurement method, uncertainty, and reference state. Compare observations only across compatible conditions.
3. Record conflicting values and experimental context. Use chemical-hazard-evidence for published safety records.

## Deliverable

A traceable physical-property comparison that retains original units and measurement context.

## Sources

- [ToolUniverse inorganic-physical-chemistry](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-inorganic-physical-chemistry/SKILL.md)
