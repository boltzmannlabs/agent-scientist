---
name: public-cancer-cohort-review
description: "Inspect public cancer genomics study definitions and cohort-level data coverage."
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

# Public Cancer Cohort Review

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `GDC_list_projects`, `cBioPortal_get_cancer_studies` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Identify the project or study release, disease cohort, and unit of analysis. Keep participant, sample, and aliquot identifiers distinct.
2. Reconcile modality availability and filtering denominators before comparing cohorts. Use aggregate public metadata or data authorized for this profile.
3. Distinguish cohort summaries from individual variant interpretation. Flag missingness and case selection that affect comparisons.

Use a consistent public cancer classification when comparing cohorts. Preserve the source terms and flag changes in cohort or disease definitions across releases.

## Deliverable

Return a cohort inventory with release, sample counts, assay coverage, and comparison limitations.

## Sources

- [ToolUniverse cancer-genomics-tcga](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-cancer-genomics-tcga/SKILL.md)
- [ToolUniverse cancer-classification](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-cancer-classification/SKILL.md)
