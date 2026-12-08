---
name: reported-pharmacokinetics-review
description: "Compare published pharmacokinetic measurements from research reports."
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

# Reported Pharmacokinetics Review

## Workflow

1. Identify the reporting population, formulation, route, sampling schedule, units, and analysis method in each source.
2. Record each reported parameter with its uncertainty, time interval, and study context. Preserve distinctions such as partial and total exposure.
3. Compare only compatible measurements and label differences in design or units. Keep conclusions descriptive and avoid dosing recommendations.

## Deliverable

Return a cited pharmacokinetic evidence table with comparability and limitations.

## Sources

- [ToolUniverse pharmacokinetics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-pharmacokinetics/SKILL.md)
