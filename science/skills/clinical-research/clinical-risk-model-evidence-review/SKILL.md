---
name: clinical-risk-model-evidence-review
description: "Appraise published clinical or polygenic risk model performance at the cohort level."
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

# Clinical Risk Model Evidence Review

## Inputs and dependencies

Published model validation reports and cohort-level metrics.

## Workflow

1. Record intended outcome, time horizon, model release, development cohort, validation cohorts, and comparison baseline.
2. Compare reported calibration, discrimination, missingness, and external validation. Retain study population and ancestry definitions where relevant.
3. Distinguish population validation from personal use. Route diagnostic test evidence to diagnostic-accuracy-evidence-review.

Use reported cohort-level performance for published therapy-response models. Preserve the outcome, follow-up period, therapy cohort definition, and external validation evidence.

## Deliverable

A cited model-validation table with metrics, uncertainty, and limits on transport across cohorts.

## Sources

- [ToolUniverse clinical-risk-scoring](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-clinical-risk-scoring/SKILL.md)
- [ToolUniverse polygenic-risk-score](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-polygenic-risk-score/SKILL.md)
- [ToolUniverse precision-medicine-stratification](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-precision-medicine-stratification/SKILL.md)
- [ToolUniverse research workflow reference](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9)
