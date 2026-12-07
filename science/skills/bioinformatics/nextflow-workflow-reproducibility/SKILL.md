---
name: nextflow-workflow-reproducibility
description: "Prepare or review a reproducible Nextflow or nf-core analysis run."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/bioinformatics
    tags: [science, bioinformatics]
  upstream:
    url: https://github.com/K-Dense-AI/scientific-agent-skills
    revision: 4c84072e38c381581b8217a314211d24cc20a4d3
---

# Nextflow Workflow Reproducibility

## Workflow

1. Identify the exact workflow release, execution profile, runtime, reference dataset, and input-sample schema. Review the existing workflow and configuration first.
2. Validate the sample sheet and resolved parameters against the selected workflow. Verify input paths are available to the chosen execution backend.
3. When a run is requested and an approved environment is available, use the declared workflow entry point. Record tool and container versions plus the report, trace, and artifacts the workflow actually emits.

For nf-core workflows, record the release tag, resolved parameters, and pinned reference bundle. Link the pipeline run report and hand the QC summary to sequencing-multiqc-report-review.

## Deliverable

Deliver a reproducible run specification or execution receipt with parameters, reference versions, outputs, and reasons for incomplete stages.

## Sources

- [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/nextflow/SKILL.md)
- [GPTomics/bioSkills](https://github.com/GPTomics/bioSkills/blob/d91ed3d563019e649dc854c56ccd62551359488a/workflow-management/nextflow-pipelines/SKILL.md)
- [ToolUniverse nfcore-pipelines](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-nfcore-pipelines/SKILL.md)
