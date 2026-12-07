---
name: structural-proteomics-evidence-review
description: "Review published structural proteomics measurements supporting submitted molecular models."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/proteomics
    tags: [science, proteomics]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Structural Proteomics Evidence Review

## Inputs and dependencies

Provided models and published structural proteomics measurements.

## Workflow

1. Record the supplied structure and experimental method, original identifiers, reported coverage, and model provenance.
2. Compare reported evidence and conflicts at the resolution supported by the measurement. Preserve ambiguous site or chain assignments.
3. Distinguish experimental constraint evidence from modeled coordinates and predictions. Route protein accession and structure mapping to protein-reference-record-review.

## Deliverable

An evidence table keyed to experimental sites and supplied structures, with model limitations.

## Sources

- [ToolUniverse structural-proteomics](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-structural-proteomics/SKILL.md)
