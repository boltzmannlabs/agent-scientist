---
name: diagnostic-accuracy-evidence-review
description: "Appraise reported diagnostic test accuracy from supplied research studies."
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

# Diagnostic Accuracy Evidence Review

## Workflow

1. Identify the index test, threshold, reference standard, recruitment design, and population. Record study-specific inclusion criteria and timing.
2. Check the reported denominators, handling of indeterminate results, and uncertainty for each metric. Preserve study-level measurements before comparing reports.
3. Review verification and selection bias, and compare performance only for compatible definitions and populations.

## Deliverable

Return a study evidence table with threshold, denominators, accuracy estimates, intervals, and applicability limits.

## Sources

- [ToolUniverse diagnostic-test-evaluation](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-diagnostic-test-evaluation/SKILL.md)
