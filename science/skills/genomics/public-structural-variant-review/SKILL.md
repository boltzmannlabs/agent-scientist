---
name: public-structural-variant-review
description: "Compare existing public human structural variant records and their reported evidence."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/genomics
    tags: [science, genomics]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Public Structural Variant Review

## Inputs and dependencies

Public reference records supplied as inputs or retrieved through an approved source.

## Workflow

1. Record genome build, variant class, orientation, breakpoint confidence, and caller or database provenance.
2. Check overlap against the correct coordinate system and distinguish identical records from approximate interval matches.
3. Keep annotations of affected features distinct from clinical classifications. Route ordinary small-variant records to human-variant-evidence-review.

## Deliverable

A cited structural variant crosswalk with breakpoint uncertainty and conflicts.

## Sources

- [ToolUniverse structural-variant-analysis](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-structural-variant-analysis/SKILL.md)
