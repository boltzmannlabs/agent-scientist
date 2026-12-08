---
name: human-variant-benchmark-appraisal
description: "Appraise published performance benchmarks for human variant predictors."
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

# Human Variant Benchmark Appraisal

## Inputs and dependencies

Published benchmark results or supplied aggregate performance tables for human variant datasets.

## Workflow

1. Confirm the benchmark release, reference population or assay context, labels, evaluated methods, and split strategy.
2. Record discrimination and calibration only where published. Check dataset overlap, reporting denominators, uncertainty, and independent replication.
3. Separate validation performance from a claim about any individual variant. Report limits on generalizing across datasets.

Treat published model-derived explanations as method outputs. Compare evidence supporting the reported explanation with independent validation metrics.

## Deliverable

A benchmark appraisal with comparability, uncertainty, and source traceability.

## Sources
- [ToolUniverse research workflow reference](https://github.com/mims-harvard/ToolUniverse/tree/9b8381515637f7e6724fd698442adf0571b604f9)
