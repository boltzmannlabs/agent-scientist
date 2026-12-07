---
name: reported-enzyme-kinetics-review
description: "Compare measured kinetic parameters for an existing benign research enzyme."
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

# Reported Enzyme Kinetics Review

## Workflow

1. Resolve enzyme identity and source report. Record assay context such as substrate identity, units, temperature, pH, and measurement design.
2. Distinguish fitted rate parameters from binding measurements and inferred selectivity. Preserve qualifiers and original units.
3. Compare metrics across comparable assay contexts and flag incompatible units or conditions without extrapolating to unobserved activity.

## Deliverable

Return a cited parameter table with original assay conditions, uncertainty, and comparability notes.

## Sources

- [ToolUniverse enzyme-kinetics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-enzyme-kinetics/SKILL.md)
