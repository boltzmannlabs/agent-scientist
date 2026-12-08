---
name: clinical-trial-protocol-review
description: "Review a provided clinical-trial protocol against its stated aims and SPIRIT reporting items."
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

# Clinical Trial Protocol Review

## Workflow

1. Establish the protocol version, amendment history, and related registry entry if provided. Track exact section locations as evidence.
2. Compare objectives, eligibility, interventions, outcomes, sample-size assumptions, monitoring, and planned analyses for internal consistency. Use SPIRIT items as a reporting checklist.
3. Distinguish missing text from a confirmed design decision and flag differences between the protocol and registry versions for review.

Separate review of protocol completeness from evaluation of statistical operating characteristics. Route prespecified interim design questions to clinical-interim-analysis-review and sample size calculations to statistical-power.

## Deliverable

Deliver a section-linked checklist of present, partial, and missing items with questions for the trial team.

## Sources

- [mims-harvard/ToolUniverse](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-clinical-trial-protocol/SKILL.md)
- [ToolUniverse clinical-trial-design](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-clinical-trial-design/SKILL.md)
