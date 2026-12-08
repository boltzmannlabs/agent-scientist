---
name: bulk-rna-count-qc
description: "Audit an existing bulk RNA count matrix and sample sheet before differential expression."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/transcriptomics
    tags: [science, transcriptomics]
  upstream:
    url: https://github.com/K-Dense-AI/scientific-agent-skills
    revision: 4c84072e38c381581b8217a314211d24cc20a4d3
---

# Bulk Rna Count Qc

## Workflow

1. Match sample IDs to the sample sheet and identify duplicated, missing, or extra columns. Check feature identifiers, organism reference version, and the dataset processing stage.
2. Verify the count matrix representation, library size summaries, and sample-level outliers. Flag normalized or log-transformed inputs when the planned method needs raw counts.
3. Review replicate structure and confounding between experimental condition and batch. Record exclusions for review, then hand the approved inputs to the existing differential-expression skill.

When the existing analysis uses DESeq2 or PyDESeq2, preserve count provenance and compare the sample grouping against the requested contrast before handing off.

## Deliverable

Deliver a read-only count QC report, a sample-to-metadata mapping, and explicit blockers before model fitting.

## Sources

- [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/bulk-rnaseq/SKILL.md)
- [ToolUniverse rnaseq-deseq2](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-rnaseq-deseq2/SKILL.md)
